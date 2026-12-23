from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.seed_data import SEED_PAPERS

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    authors TEXT NOT NULL DEFAULT '',
    year INTEGER,
    venue TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    source_type TEXT NOT NULL DEFAULT 'text',
    raw_text TEXT NOT NULL DEFAULT '',
    objective TEXT NOT NULL DEFAULT '',
    method TEXT NOT NULL DEFAULT '',
    datasets TEXT NOT NULL DEFAULT '',
    metrics TEXT NOT NULL DEFAULT '',
    strengths TEXT NOT NULL DEFAULT '',
    limitations TEXT NOT NULL DEFAULT '',
    key_quotes_json TEXT NOT NULL DEFAULT '[]',
    notes TEXT NOT NULL DEFAULT '',
    extractor_mode TEXT NOT NULL DEFAULT 'offline',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS paper_tags (
    paper_id INTEGER NOT NULL,
    tag TEXT NOT NULL,
    PRIMARY KEY (paper_id, tag),
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_paper_tags_tag ON paper_tags(tag);
CREATE INDEX IF NOT EXISTS idx_papers_year ON papers(year);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL,
    mode TEXT NOT NULL,
    model_name TEXT NOT NULL DEFAULT 'offline-nlp-v1',
    duration_ms REAL NOT NULL DEFAULT 0.0,
    char_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _normalize_tags(raw_tags: Any) -> list[str]:
    if not raw_tags:
        return []
    if isinstance(raw_tags, str):
        items = [part.strip() for part in raw_tags.split(",")]
    else:
        items = [str(part).strip() for part in raw_tags]
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        clean = item.lower().strip("# ")
        if clean and clean not in seen:
            seen.add(clean)
            result.append(clean[:40])
    return result[:10]


def _normalize_quotes(raw_quotes: Any) -> list[str]:
    if not raw_quotes:
        return []
    if isinstance(raw_quotes, str):
        try:
            parsed = json.loads(raw_quotes)
            if isinstance(parsed, list):
                raw_quotes = parsed
            else:
                raw_quotes = [raw_quotes]
        except json.JSONDecodeError:
            raw_quotes = [line.strip() for line in raw_quotes.splitlines() if line.strip()]
    return [str(q).strip() for q in raw_quotes if str(q).strip()][:5]


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def seed_if_empty(self) -> int:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            if count > 0:
                return 0

        inserted = 0
        for item in SEED_PAPERS:
            self.create_paper(
                item,
                run_meta={
                    "mode": "offline",
                    "model_name": "seed-curated-v1",
                    "duration_ms": 1.2,
                    "char_count": len(str(item.get("raw_text", ""))),
                },
            )
            inserted += 1
        return inserted

    def _hydrate_rows(self, conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
        if not rows:
            return []
        ids = [int(r["id"]) for r in rows]
        placeholders = ",".join("?" for _ in ids)
        tag_rows = conn.execute(
            f"SELECT paper_id, tag FROM paper_tags WHERE paper_id IN ({placeholders}) ORDER BY tag",
            ids,
        ).fetchall()
        tags_map: dict[int, list[str]] = {pid: [] for pid in ids}
        for tr in tag_rows:
            tags_map[int(tr["paper_id"])].append(str(tr["tag"]))

        result: list[dict[str, Any]] = []
        for row in rows:
            pid = int(row["id"])
            try:
                quotes = json.loads(row["key_quotes_json"] or "[]")
                if not isinstance(quotes, list):
                    quotes = []
            except json.JSONDecodeError:
                quotes = []
            result.append(
                {
                    "id": pid,
                    "title": row["title"],
                    "authors": row["authors"],
                    "year": row["year"],
                    "venue": row["venue"],
                    "url": row["url"],
                    "source_type": row["source_type"],
                    "raw_text": row["raw_text"],
                    "objective": row["objective"],
                    "method": row["method"],
                    "datasets": row["datasets"],
                    "metrics": row["metrics"],
                    "strengths": row["strengths"],
                    "limitations": row["limitations"],
                    "key_quotes": quotes,
                    "notes": row["notes"],
                    "extractor_mode": row["extractor_mode"],
                    "tags": tags_map.get(pid, []),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            )
        return result

    def list_papers(
        self,
        q: str | None = None,
        tag: str | None = None,
        year: int | None = None,
        ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if q and q.strip():
            like = f"%{q.strip().lower()}%"
            clauses.append(
                "("
                "LOWER(p.title) LIKE ? OR LOWER(p.authors) LIKE ? OR LOWER(p.objective) LIKE ? "
                "OR LOWER(p.method) LIKE ? OR LOWER(p.datasets) LIKE ? OR LOWER(p.metrics) LIKE ? "
                "OR LOWER(p.notes) LIKE ? OR EXISTS ("
                "SELECT 1 FROM paper_tags pt2 WHERE pt2.paper_id = p.id AND LOWER(pt2.tag) LIKE ?"
                "))"
            )
            params.extend([like] * 8)

        if tag and tag.strip():
            clauses.append(
                "EXISTS (SELECT 1 FROM paper_tags pt WHERE pt.paper_id = p.id AND LOWER(pt.tag) = ?)"
            )
            params.append(tag.strip().lower())

        if year is not None:
            clauses.append("p.year = ?")
            params.append(int(year))

        if ids:
            placeholders = ",".join("?" for _ in ids)
            clauses.append(f"p.id IN ({placeholders})")
            params.extend(int(i) for i in ids)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT p.* FROM papers p {where_sql} ORDER BY COALESCE(p.year, 0) DESC, p.id DESC"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return self._hydrate_rows(conn, rows)

    def get_paper(self, paper_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM papers WHERE id = ?", (int(paper_id),)).fetchone()
            if row is None:
                return None
            return self._hydrate_rows(conn, [row])[0]

    def create_paper(
        self,
        data: dict[str, Any],
        run_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        quotes = _normalize_quotes(data.get("key_quotes"))
        tags = _normalize_tags(data.get("tags"))
        year_val = data.get("year")
        year_int = int(year_val) if year_val not in (None, "") else None

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO papers (
                    title, authors, year, venue, url, source_type, raw_text,
                    objective, method, datasets, metrics, strengths, limitations,
                    key_quotes_json, notes, extractor_mode, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(data.get("title", "")).strip() or "Untitled Paper",
                    str(data.get("authors", "")).strip(),
                    year_int,
                    str(data.get("venue", "")).strip(),
                    str(data.get("url", "")).strip(),
                    str(data.get("source_type", "text")).strip() or "text",
                    str(data.get("raw_text", "")),
                    str(data.get("objective", "")).strip(),
                    str(data.get("method", "")).strip(),
                    str(data.get("datasets", "")).strip(),
                    str(data.get("metrics", "")).strip(),
                    str(data.get("strengths", "")).strip(),
                    str(data.get("limitations", "")).strip(),
                    json.dumps(quotes, ensure_ascii=False),
                    str(data.get("notes", "")).strip(),
                    str(data.get("extractor_mode", "offline")).strip() or "offline",
                    now,
                    now,
                ),
            )
            paper_id = int(cur.lastrowid)
            if tags:
                conn.executemany(
                    "INSERT OR IGNORE INTO paper_tags (paper_id, tag) VALUES (?, ?)",
                    [(paper_id, tag) for tag in tags],
                )
            if run_meta:
                conn.execute(
                    """
                    INSERT INTO analysis_runs (paper_id, mode, model_name, duration_ms, char_count, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        paper_id,
                        str(run_meta.get("mode", "offline")),
                        str(run_meta.get("model_name", "offline-nlp-v1")),
                        float(run_meta.get("duration_ms", 0.0)),
                        int(run_meta.get("char_count", 0)),
                        now,
                    ),
                )
            row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
            return self._hydrate_rows(conn, [row])[0]

    def update_paper(
        self,
        paper_id: int,
        patch: dict[str, Any],
        run_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        allowed_fields = {
            "title",
            "authors",
            "year",
            "venue",
            "url",
            "objective",
            "method",
            "datasets",
            "metrics",
            "strengths",
            "limitations",
            "notes",
            "extractor_mode",
        }
        with self._connect() as conn:
            exists = conn.execute("SELECT id FROM papers WHERE id = ?", (int(paper_id),)).fetchone()
            if exists is None:
                return None

            updates: list[str] = []
            params: list[Any] = []
            for key in allowed_fields:
                if key in patch and patch[key] is not None:
                    val = patch[key]
                    if key == "year":
                        val = int(val) if val != "" else None
                    elif key == "url":
                        clean_url = str(val).strip()
                        val = clean_url if clean_url.lower().startswith(("http://", "https://")) else ""
                    else:
                        val = str(val).strip()
                    updates.append(f"{key} = ?")
                    params.append(val)

            if "key_quotes" in patch and patch["key_quotes"] is not None:
                updates.append("key_quotes_json = ?")
                params.append(json.dumps(_normalize_quotes(patch["key_quotes"]), ensure_ascii=False))

            now = _utc_now()
            updates.append("updated_at = ?")
            params.append(now)
            params.append(int(paper_id))

            conn.execute(f"UPDATE papers SET {', '.join(updates)} WHERE id = ?", params)

            if "tags" in patch and patch["tags"] is not None:
                conn.execute("DELETE FROM paper_tags WHERE paper_id = ?", (int(paper_id),))
                tags = _normalize_tags(patch["tags"])
                if tags:
                    conn.executemany(
                        "INSERT OR IGNORE INTO paper_tags (paper_id, tag) VALUES (?, ?)",
                        [(int(paper_id), tag) for tag in tags],
                    )

            if run_meta:
                conn.execute(
                    """
                    INSERT INTO analysis_runs (paper_id, mode, model_name, duration_ms, char_count, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(paper_id),
                        str(run_meta.get("mode", "offline")),
                        str(run_meta.get("model_name", "offline-nlp-v1")),
                        float(run_meta.get("duration_ms", 0.0)),
                        int(run_meta.get("char_count", 0)),
                        now,
                    ),
                )

            row = conn.execute("SELECT * FROM papers WHERE id = ?", (int(paper_id),)).fetchone()
            return self._hydrate_rows(conn, [row])[0]

    def delete_paper(self, paper_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM papers WHERE id = ?", (int(paper_id),))
            return cur.rowcount > 0

    def all_tags(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT tag, COUNT(*) AS count FROM paper_tags GROUP BY tag ORDER BY count DESC, tag ASC"
            ).fetchall()
            return [{"tag": str(r["tag"]), "count": int(r["count"])} for r in rows]

    def stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            papers_count = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            tags_count = conn.execute("SELECT COUNT(DISTINCT tag) FROM paper_tags").fetchone()[0]
            runs_row = conn.execute(
                "SELECT COUNT(*) AS cnt, AVG(duration_ms) AS avg_ms FROM analysis_runs"
            ).fetchone()
        db_bytes = 0
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(f"{self.db_path}{suffix}")
            if candidate.exists():
                db_bytes += candidate.stat().st_size
        return {
            "papers_count": int(papers_count),
            "unique_tags_count": int(tags_count),
            "analysis_runs_count": int(runs_row["cnt"] or 0),
            "avg_analysis_ms": round(float(runs_row["avg_ms"] or 0.0), 2),
            "db_size_kb": round(db_bytes / 1024.0, 2),
        }
