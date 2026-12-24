from __future__ import annotations

import resource
import sys
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import Settings, load_settings
from app.db import Database
from app.exporter import render_sources_review_markdown
from app.extractor import (
    PdfValidationError,
    extract_structured_with_optional_llm,
    extract_text_from_pdf_bytes,
)
from app.graph import build_similarity_graph, find_similar_papers

STATIC_DIR = Path(__file__).resolve().parent / "static"


class TextIngestRequest(BaseModel):
    title: str = Field(default="", max_length=250)
    authors: str = Field(default="", max_length=400)
    year: int | None = Field(default=None, ge=1950, le=2035)
    venue: str = Field(default="", max_length=150)
    url: str = Field(default="", max_length=500)
    raw_text: str = Field(min_length=20, max_length=150_000)
    tags: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=4000)
    use_llm: bool = False


class PaperUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=250)
    authors: str | None = Field(default=None, max_length=400)
    year: int | None = Field(default=None, ge=1950, le=2035)
    venue: str | None = Field(default=None, max_length=150)
    url: str | None = Field(default=None, max_length=500)
    objective: str | None = Field(default=None, max_length=2000)
    method: str | None = Field(default=None, max_length=2000)
    datasets: str | None = Field(default=None, max_length=1000)
    metrics: str | None = Field(default=None, max_length=1000)
    strengths: str | None = Field(default=None, max_length=2000)
    limitations: str | None = Field(default=None, max_length=2000)
    key_quotes: list[str] | None = None
    tags: list[str] | None = None
    notes: str | None = Field(default=None, max_length=4000)


class ReanalyzeRequest(BaseModel):
    use_llm: bool = False


def _rss_memory_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes; Linux reports kilobytes.
    if sys.platform == "darwin":
        return round(usage / (1024.0 * 1024.0), 2)
    return round(usage / 1024.0, 2)


def _parse_id_list(raw_ids: str | None) -> list[int] | None:
    if not raw_ids or not raw_ids.strip():
        return None
    parsed: list[int] = []
    for part in raw_ids.split(","):
        token = part.strip()
        if not token:
            continue
        if not token.isdigit():
            raise HTTPException(status_code=400, detail="Параметр ids должен содержать числа через запятую.")
        parsed.append(int(token))
    return parsed or None


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    db = Database(cfg.db_path)
    db.seed_if_empty()
    started_at = time.monotonic()

    app = FastAPI(
        title="PaperLens",
        description="Локальный веб-инструмент для разбора научных статей и сборки обзора литературы.",
        version="1.0.0",
    )
    app.state.settings = cfg
    app.state.db = db

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": app.version,
            "uptime_sec": round(time.monotonic() - started_at, 2),
            "memory_rss_mb": _rss_memory_mb(),
            "config": cfg.public_summary(),
            "stats": db.stats(),
        }

    @app.get("/api/tags")
    def list_tags() -> dict[str, Any]:
        return {"tags": db.all_tags()}

    @app.get("/api/papers")
    def list_papers(
        q: str | None = Query(default=None),
        tag: str | None = Query(default=None),
        year: int | None = Query(default=None),
    ) -> dict[str, Any]:
        papers = db.list_papers(q=q, tag=tag, year=year)
        return {"papers": papers, "total": len(papers)}

    @app.get("/api/papers/{paper_id}")
    def get_paper(paper_id: int) -> dict[str, Any]:
        paper = db.get_paper(paper_id)
        if paper is None:
            raise HTTPException(status_code=404, detail="Статья не найдена.")
        all_papers = db.list_papers()
        similar = find_similar_papers(all_papers, target_id=paper_id, top_k=3)
        return {"paper": paper, "similar": similar}

    @app.post("/api/papers/ingest-text", status_code=201)
    def ingest_text(payload: TextIngestRequest) -> dict[str, Any]:
        extracted = extract_structured_with_optional_llm(
            payload.raw_text,
            cfg,
            use_llm=payload.use_llm,
            title=payload.title,
            authors=payload.authors,
            year=payload.year,
            venue=payload.venue,
            url=payload.url,
            tags=payload.tags,
        )
        source_type = "arxiv" if "arxiv.org" in extracted.url.lower() else "text"
        created = db.create_paper(
            extracted.to_record(source_type=source_type, raw_text=payload.raw_text, notes=payload.notes),
            run_meta={
                "mode": extracted.extractor_mode,
                "model_name": extracted.model_name,
                "duration_ms": extracted.duration_ms,
                "char_count": len(payload.raw_text),
            },
        )
        return {
            "paper": created,
            "duration_ms": extracted.duration_ms,
            "fallback_reason": extracted.fallback_reason,
        }

    @app.post("/api/papers/upload-pdf", status_code=201)
    async def upload_pdf(
        file: UploadFile = File(...),
        title: str = Form(default=""),
        authors: str = Form(default=""),
        year: str = Form(default=""),
        venue: str = Form(default=""),
        url: str = Form(default=""),
        tags: str = Form(default=""),
        notes: str = Form(default=""),
        use_llm: bool = Form(default=False),
    ) -> dict[str, Any]:
        content = await file.read()
        try:
            raw_text, pdf_meta = extract_text_from_pdf_bytes(
                content=content,
                filename=file.filename or "document.pdf",
                max_pdf_bytes=cfg.max_pdf_bytes,
                max_pdf_pages=cfg.max_pdf_pages,
            )
        except PdfValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

        parsed_year: int | None = None
        if year.strip():
            if not year.strip().isdigit():
                raise HTTPException(status_code=400, detail="Поле года должно быть числом.")
            parsed_year = int(year.strip())

        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        extracted = extract_structured_with_optional_llm(
            raw_text,
            cfg,
            use_llm=use_llm,
            title=title.strip() or pdf_meta.get("title", ""),
            authors=authors.strip() or pdf_meta.get("authors", ""),
            year=parsed_year,
            venue=venue,
            url=url,
            tags=tag_list,
        )
        created = db.create_paper(
            extracted.to_record(source_type="pdf", raw_text=raw_text, notes=notes),
            run_meta={
                "mode": extracted.extractor_mode,
                "model_name": extracted.model_name,
                "duration_ms": extracted.duration_ms,
                "char_count": len(raw_text),
            },
        )
        return {
            "paper": created,
            "pdf_pages": int(pdf_meta.get("page_count", "0")),
            "safe_filename": pdf_meta.get("safe_filename", ""),
            "duration_ms": extracted.duration_ms,
            "fallback_reason": extracted.fallback_reason,
        }

    @app.patch("/api/papers/{paper_id}")
    def update_paper(paper_id: int, payload: PaperUpdateRequest) -> dict[str, Any]:
        patch = payload.model_dump(exclude_unset=True)
        updated = db.update_paper(paper_id, patch)
        if updated is None:
            raise HTTPException(status_code=404, detail="Статья не найдена.")
        return {"paper": updated}

    @app.post("/api/papers/{paper_id}/reanalyze")
    def reanalyze_paper(paper_id: int, payload: ReanalyzeRequest) -> dict[str, Any]:
        paper = db.get_paper(paper_id)
        if paper is None:
            raise HTTPException(status_code=404, detail="Статья не найдена.")
        source_text = paper.get("raw_text") or f"{paper['title']}\n{paper['objective']}\n{paper['method']}"
        extracted = extract_structured_with_optional_llm(
            source_text,
            cfg,
            use_llm=payload.use_llm,
            title=paper["title"],
            authors=paper["authors"],
            year=paper["year"],
            venue=paper["venue"],
            url=paper["url"],
            tags=paper["tags"],
        )
        updated = db.update_paper(
            paper_id,
            {
                "objective": extracted.objective,
                "method": extracted.method,
                "datasets": extracted.datasets,
                "metrics": extracted.metrics,
                "strengths": extracted.strengths,
                "limitations": extracted.limitations,
                "key_quotes": extracted.key_quotes,
                "tags": extracted.tags,
                "extractor_mode": extracted.extractor_mode,
            },
            run_meta={
                "mode": extracted.extractor_mode,
                "model_name": extracted.model_name,
                "duration_ms": extracted.duration_ms,
                "char_count": len(source_text),
            },
        )
        return {
            "paper": updated,
            "duration_ms": extracted.duration_ms,
            "fallback_reason": extracted.fallback_reason,
        }

    @app.delete("/api/papers/{paper_id}")
    def delete_paper(paper_id: int) -> dict[str, Any]:
        if not db.delete_paper(paper_id):
            raise HTTPException(status_code=404, detail="Статья не найдена.")
        return {"deleted": True, "id": paper_id}

    @app.get("/api/matrix")
    def comparison_matrix(
        q: str | None = Query(default=None),
        tag: str | None = Query(default=None),
        year: int | None = Query(default=None),
        ids: str | None = Query(default=None),
    ) -> dict[str, Any]:
        id_list = _parse_id_list(ids)
        papers = db.list_papers(q=q, tag=tag, year=year, ids=id_list)
        rows = [
            {
                "id": p["id"],
                "title": p["title"],
                "authors": p["authors"],
                "year": p["year"],
                "venue": p["venue"],
                "url": p["url"],
                "objective": p["objective"],
                "method": p["method"],
                "datasets": p["datasets"],
                "metrics": p["metrics"],
                "strengths": p["strengths"],
                "limitations": p["limitations"],
                "tags": p["tags"],
                "extractor_mode": p["extractor_mode"],
            }
            for p in papers
        ]
        return {"rows": rows, "total": len(rows)}

    @app.get("/api/graph")
    def similarity_graph(
        threshold: float = Query(default=0.06, ge=0.0, le=1.0),
        tag: str | None = Query(default=None),
    ) -> dict[str, Any]:
        papers = db.list_papers(tag=tag)
        return build_similarity_graph(papers, threshold=threshold)

    @app.get("/api/export/markdown")
    def export_markdown(
        ids: str | None = Query(default=None),
        title: str = Query(default="Обзор источников (PaperLens)"),
        download: bool = Query(default=True),
    ) -> PlainTextResponse:
        id_list = _parse_id_list(ids)
        papers = db.list_papers(ids=id_list)
        markdown = render_sources_review_markdown(papers, review_title=title)
        headers: dict[str, str] = {}
        if download:
            headers["Content-Disposition"] = 'attachment; filename="sources_review.md"'
        return PlainTextResponse(content=markdown, media_type="text/markdown; charset=utf-8", headers=headers)

    return app


app = create_app()
