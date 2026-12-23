from __future__ import annotations

import io
import json
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer

from app.config import Settings

MAX_EXTRACTED_CHARS = 120_000

KNOWN_DATASETS: list[str] = [
    "WMT 2014", "WMT14", "WMT", "SQuAD", "GLUE", "SuperGLUE", "MMLU", "GSM8K",
    "HumanEval", "MBPP", "Natural Questions", "TriviaQA", "WebQuestions",
    "HotpotQA", "FEVER", "MS MARCO", "WikiSQL", "SAMSum", "MNLI", "E2E NLG",
    "WebNLG", "DART", "ImageNet", "COCO", "CIFAR-10", "CIFAR-100", "WikiText",
    "OpenWebText", "Long Range Arena", "Path-X", "ALFWorld", "WebShop",
    "HH-RLHF", "Anthropic HH-RLHF", "TL;DR", "IMDb", "AlpacaEval", "MT-Bench",
    "C4", "The Pile", "BookCorpus", "Wikipedia", "arXiv", "PubMed", "Common Crawl",
]

KNOWN_METRICS: list[str] = [
    "BLEU", "ROUGE-L", "ROUGE-1", "ROUGE-2", "ROUGE", "Exact Match", "EM",
    "F1", "Macro F1", "Accuracy", "Perplexity", "PPL", "MRR", "NDCG", "mAP",
    "Pass@1", "Pass@10", "Win Rate", "AUC", "ROC-AUC", "Latency", "Throughput",
    "FLOPs", "VRAM", "HBM", "Memory", "Speedup", "Success Rate",
]

DOMAIN_TAG_PATTERNS: dict[str, list[str]] = {
    "transformer": [r"\btransformer\b", r"\bself-attention\b", r"\bmulti-head\b"],
    "attention": [r"\battention\b", r"\bflashattention\b", r"\bsoftmax\b"],
    "llm": [r"\blarge language model", r"\bllm\b", r"\bgpt-", r"\bllama\b", r"\bqwen\b"],
    "rag": [r"\bretrieval-augmented\b", r"\brag\b", r"\bdense passage retriever\b", r"\bdpr\b"],
    "retrieval": [r"\bretriev", r"\bvector index\b", r"\bembedding\b", r"\bbm25\b"],
    "peft": [r"\blora\b", r"\blow-rank\b", r"\bpeft\b", r"\badapter\b", r"\bqlora\b"],
    "fine-tuning": [r"\bfine-tun", r"\bfinetun", r"\bдообуч"],
    "alignment": [r"\brlhf\b", r"\bdpo\b", r"\bpreference optimization\b", r"\bppo\b", r"\balignment\b"],
    "agents": [r"\bagent\b", r"\breact\b", r"\btool use\b", r"\btool-use\b", r"\baction\b.*\bobservation\b"],
    "reasoning": [r"\bchain-of-thought\b", r"\breasoning\b", r"\bcot\b"],
    "efficiency": [r"\bmemory-efficient\b", r"\bspeedup\b", r"\bquantization\b", r"\blatency\b", r"\bthroughput\b", r"\bo\(n\)\b"],
    "computer-vision": [r"\bimagenet\b", r"\bcoco\b", r"\bdetection\b", r"\bsegmentation\b", r"\bvit\b", r"\bdiffusion\b"],
    "nlp": [r"\bnlp\b", r"\btranslation\b", r"\bsummarization\b", r"\bquestion answering\b", r"\blanguage generation\b"],
}

OBJECTIVE_MARKERS = (
    "we address", "we aim", "our goal", "we study", "to overcome", "problem",
    "challenge", "dominant", "prohibitively expensive", "limited", "bottleneck",
    "цель", "задача", "проблема", "решаем",
)
METHOD_MARKERS = (
    "we propose", "we introduce", "we present", "we derive", "architecture",
    "algorithm", "method", "framework", "paradigm", "mechanism", "combines",
    "tiling", "low-rank", "loss", "interleaves", "предлагаем", "метод", "подход", "архитектура",
)
STRENGTH_MARKERS = (
    "outperform", "achieve", "improve", "reduce", "faster", "speedup",
    "state-of-the-art", "superior", "matches or exceeds", "zero additional",
    "surpasses", "simpler", "more factual", "превосход", "ускоря", "улучша", "снижа",
)
LIMITATION_MARKERS = (
    "limitation", "however", "drawback", "remains", "sensitive", "sensitivity",
    "reliance on", "occasional", "future work", "bottleneck", "cost", "overhead",
    "ограничен", "недостат", "сложность", "однако",
)

STOP_TAGS = {
    "paper", "model", "models", "method", "methods", "task", "tasks", "results",
    "using", "based", "proposed", "approach", "data", "training", "learning",
    "network", "networks", "show", "shows", "performance", "large", "new",
}


class PdfValidationError(ValueError):
    """Raised when an uploaded PDF violates security or format constraints."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class ExtractedPaper:
    title: str
    authors: str
    year: int | None
    venue: str
    url: str
    objective: str
    method: str
    datasets: str
    metrics: str
    strengths: str
    limitations: str
    key_quotes: list[str]
    tags: list[str]
    extractor_mode: str
    model_name: str
    duration_ms: float
    fallback_reason: str | None = None

    def to_record(self, source_type: str, raw_text: str, notes: str = "") -> dict[str, Any]:
        return {
            "title": self.title,
            "authors": self.authors,
            "year": self.year,
            "venue": self.venue,
            "url": self.url,
            "source_type": source_type,
            "raw_text": raw_text,
            "objective": self.objective,
            "method": self.method,
            "datasets": self.datasets,
            "metrics": self.metrics,
            "strengths": self.strengths,
            "limitations": self.limitations,
            "key_quotes": self.key_quotes,
            "tags": self.tags,
            "notes": notes,
            "extractor_mode": self.extractor_mode,
        }


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal and control characters from uploaded filenames."""
    base = filename.replace("\\", "/").split("/")[-1]
    clean = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip(" .")
    return clean[:120] or "uploaded.pdf"


def extract_arxiv_url(text: str, explicit_url: str = "") -> str:
    url = explicit_url.strip()
    if url:
        m_only_id = re.fullmatch(r"(?:arxiv:)?(\d{4}\.\d{4,5}(?:v\d+)?)", url, re.IGNORECASE)
        if m_only_id:
            return f"https://arxiv.org/abs/{m_only_id.group(1)}"
        if re.match(r"^https?://", url, re.IGNORECASE):
            return url
        return ""

    match = re.search(r"arxiv[:\s/]+(\d{4}\.\d{4,5}(?:v\d+)?)", text, re.IGNORECASE)
    if match:
        return f"https://arxiv.org/abs/{match.group(1)}"
    return ""


def extract_text_from_pdf_bytes(
    content: bytes,
    filename: str,
    max_pdf_bytes: int,
    max_pdf_pages: int,
) -> tuple[str, dict[str, str]]:
    """Validate and safely extract text and metadata from a PDF byte buffer."""
    safe_name = sanitize_filename(filename)
    if not safe_name.lower().endswith(".pdf"):
        raise PdfValidationError("Поддерживаются только файлы с расширением .pdf.", status_code=400)
    if not content:
        raise PdfValidationError("Загруженный PDF-файл пуст.", status_code=400)
    if len(content) > max_pdf_bytes:
        limit_mb = max_pdf_bytes // (1024 * 1024)
        raise PdfValidationError(f"Файл превышает лимит {limit_mb} МБ.", status_code=413)
    if not content[:8].startswith(b"%PDF-"):
        raise PdfValidationError("Файл не похож на корректный PDF (отсутствует сигнатура %PDF-).", status_code=400)

    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        raise PdfValidationError(f"Не удалось прочитать PDF: {exc.__class__.__name__}.", status_code=400) from exc

    if reader.is_encrypted:
        raise PdfValidationError("Зашифрованные PDF с паролем не поддерживаются.", status_code=400)

    page_count = len(reader.pages)
    if page_count == 0:
        raise PdfValidationError("В PDF нет страниц.", status_code=400)
    if page_count > max_pdf_pages:
        raise PdfValidationError(
            f"Слишком много страниц ({page_count}). Допустимый лимит: {max_pdf_pages}.",
            status_code=413,
        )

    chunks: list[str] = []
    total_chars = 0
    for page in reader.pages:
        page_text = (page.extract_text() or "").strip()
        if page_text:
            chunks.append(page_text)
            total_chars += len(page_text)
            if total_chars >= MAX_EXTRACTED_CHARS:
                break

    full_text = "\n\n".join(chunks)[:MAX_EXTRACTED_CHARS].strip()
    if not full_text:
        raise PdfValidationError(
            "В PDF не найден текстовый слой (возможно, это скан без OCR). Вставьте текст вручную.",
            status_code=422,
        )

    meta = reader.metadata or {}
    meta_title = str(getattr(meta, "title", "") or "").strip()
    meta_author = str(getattr(meta, "author", "") or "").strip()
    fallback_title = safe_name[:-4].replace("_", " ").replace("-", " ").strip()

    return full_text, {
        "title": meta_title if len(meta_title) >= 4 else fallback_title,
        "authors": meta_author,
        "safe_filename": safe_name,
        "page_count": str(page_count),
    }


def _clean_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"-\n([a-zа-яё])", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_sentences(text: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    # Protect common abbreviations and decimal numbers before splitting.
    protected = re.sub(r"\b(et al|e\.g|i\.e|Fig|Eq|Sec|vs)\.", r"\1<DOT>", normalized)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZА-ЯЁ0-9\"(])", protected)
    sentences: list[str] = []
    for part in parts:
        sent = part.replace("<DOT>", ".").strip()
        if len(sent) >= 24:
            sentences.append(sent)
    return sentences


def _pick_best_sentences(
    sentences: list[str],
    markers: tuple[str, ...],
    max_items: int = 2,
    fallback_index: int | None = None,
) -> str:
    scored: list[tuple[int, int, str]] = []
    for idx, sent in enumerate(sentences):
        lower = sent.lower()
        score = sum(2 if " " in m else 1 for m in markers if m in lower)
        if score > 0:
            # Slight preference for moderate-length, informative sentences.
            if 50 <= len(sent) <= 280:
                score += 1
            scored.append((score, -idx, sent))
    scored.sort(reverse=True)
    chosen = [s for _, _, s in scored[:max_items]]
    if not chosen and fallback_index is not None and 0 <= fallback_index < len(sentences):
        chosen = [sentences[fallback_index]]
    return " ".join(chosen)[:600]


def _extract_datasets(text: str) -> str:
    found: list[str] = []
    lower_seen: set[str] = set()
    for name in KNOWN_DATASETS:
        pattern = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
        if re.search(pattern, text, re.IGNORECASE):
            key = name.lower()
            if key not in lower_seen:
                lower_seen.add(key)
                found.append(name)
    return ", ".join(found[:8]) if found else "Не выделены явно в фрагменте текста"


def _extract_metrics(text: str) -> str:
    highlights: list[str] = []
    seen: set[str] = set()

    # Match patterns like "28.4 BLEU", "61% win rate", "3x speedup", "F1 of 89.2"
    metric_alt = "|".join(re.escape(m) for m in sorted(KNOWN_METRICS, key=len, reverse=True))
    numeric_before = re.finditer(
        rf"(\+?\d+(?:\.\d+)?\s*(?:%|x|ms|s|GB|MB)?\s+(?:{metric_alt}))",
        text,
        re.IGNORECASE,
    )
    numeric_after = re.finditer(
        rf"((?:{metric_alt})(?:\s+score|\s+of|\s*[:=])?\s+\+?\d+(?:\.\d+)?\s*(?:%|x)?)",
        text,
        re.IGNORECASE,
    )
    for match in list(numeric_before) + list(numeric_after):
        val = re.sub(r"\s+", " ", match.group(1)).strip(" .,:;")
        key = val.lower()
        if key not in seen:
            seen.add(key)
            highlights.append(val)
        if len(highlights) >= 6:
            break

    if not highlights:
        for name in KNOWN_METRICS:
            pattern = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
            if re.search(pattern, text, re.IGNORECASE):
                key = name.lower()
                if key not in seen:
                    seen.add(key)
                    highlights.append(name)
            if len(highlights) >= 6:
                break

    return ", ".join(highlights) if highlights else "Не выделены явно в фрагменте текста"


def _extract_year(text: str, explicit_year: int | None) -> int | None:
    if explicit_year is not None:
        return explicit_year
    # Check arXiv ID prefix YYMM first (e.g. 2305.18290 -> 2023)
    arxiv_match = re.search(r"arxiv[:\s/]+(\d{2})\d{2}\.\d{4,5}", text, re.IGNORECASE)
    if arxiv_match:
        yy = int(arxiv_match.group(1))
        return 2000 + yy if yy <= 35 else 1900 + yy
    years = [int(y) for y in re.findall(r"\b(199\d|20[0-2]\d)\b", text)]
    if years:
        return max(years)
    return None


def _extract_tags(text: str, explicit_tags: list[str] | None = None) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()

    def _add(tag: str) -> None:
        clean = re.sub(r"[^a-zа-яё0-9-]+", "-", tag.lower().strip()).strip("-")
        if clean and len(clean) >= 2 and clean not in STOP_TAGS and clean not in seen:
            seen.add(clean)
            tags.append(clean[:32])

    for tag in explicit_tags or []:
        _add(tag)

    lower = text.lower()
    for tag_name, patterns in DOMAIN_TAG_PATTERNS.items():
        if any(re.search(pat, lower) for pat in patterns):
            _add(tag_name)

    if len(tags) < 5 and len(text) >= 40:
        try:
            vec = TfidfVectorizer(
                stop_words="english",
                ngram_range=(1, 2),
                max_features=30,
                token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9-]{2,}\b",
            )
            matrix = vec.fit_transform([text])
            scores = matrix.toarray()[0]
            terms = vec.get_feature_names_out()
            ranked = sorted(zip(scores, terms), reverse=True)
            for _, term in ranked:
                if len(tags) >= 6:
                    break
                if term not in STOP_TAGS and not term.isdigit():
                    _add(term)
        except ValueError:
            pass

    return tags[:7] or ["research"]


def _extract_quotes(sentences: list[str]) -> list[str]:
    if not sentences:
        return []
    scored: list[tuple[int, int, str]] = []
    for idx, sent in enumerate(sentences):
        if not (45 <= len(sent) <= 260):
            continue
        score = 0
        if re.search(r"\d+(?:\.\d+)?\s*(?:%|x|BLEU|EM|F1|ROUGE)", sent, re.IGNORECASE):
            score += 3
        lower = sent.lower()
        if any(m in lower for m in ("we propose", "we introduce", "outperform", "achieves", "show that")):
            score += 2
        if idx < 4:
            score += 1
        scored.append((score, -idx, sent))
    scored.sort(reverse=True)
    quotes: list[str] = []
    for _, _, sent in scored:
        if sent not in quotes:
            quotes.append(sent)
        if len(quotes) >= 2:
            break
    if not quotes and sentences:
        quotes.append(sentences[0][:240])
    return quotes


def _guess_title(text: str, explicit_title: str) -> str:
    if explicit_title.strip():
        return explicit_title.strip()[:220]
    for line in text.splitlines():
        clean = line.strip()
        if 8 <= len(clean) <= 180 and not clean.lower().startswith(("abstract", "http", "arxiv:")):
            return clean
    return "Untitled Paper"


def extract_structured_offline(
    raw_text: str,
    *,
    title: str = "",
    authors: str = "",
    year: int | None = None,
    venue: str = "",
    url: str = "",
    tags: list[str] | None = None,
) -> ExtractedPaper:
    started = time.perf_counter()
    cleaned = _clean_whitespace(raw_text)
    sentences = _split_sentences(cleaned)

    resolved_title = _guess_title(cleaned, title)
    resolved_url = extract_arxiv_url(cleaned, url)
    resolved_year = _extract_year(f"{cleaned} {resolved_url}", year)

    objective = _pick_best_sentences(sentences, OBJECTIVE_MARKERS, max_items=2, fallback_index=0)
    method = _pick_best_sentences(
        sentences,
        METHOD_MARKERS,
        max_items=2,
        fallback_index=1 if len(sentences) > 1 else 0,
    )
    strengths = _pick_best_sentences(sentences, STRENGTH_MARKERS, max_items=2)
    limitations = _pick_best_sentences(sentences, LIMITATION_MARKERS, max_items=2)

    if not strengths:
        strengths = "Подтверждает практическую применимость подхода на тестовых наборах из статьи."
    if not limitations:
        limitations = "Явные ограничения в тексте не перечислены; стоит проверить требования к данным и ресурсам."

    datasets = _extract_datasets(cleaned)
    metrics = _extract_metrics(cleaned)
    quotes = _extract_quotes(sentences)
    extracted_tags = _extract_tags(f"{resolved_title}\n{cleaned}", tags)

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    return ExtractedPaper(
        title=resolved_title,
        authors=authors.strip() or "Авторы не указаны",
        year=resolved_year,
        venue=venue.strip() or "Preprint / arXiv",
        url=resolved_url,
        objective=objective,
        method=method,
        datasets=datasets,
        metrics=metrics,
        strengths=strengths,
        limitations=limitations,
        key_quotes=quotes,
        tags=extracted_tags,
        extractor_mode="offline",
        model_name="offline-nlp-tfidf-v1",
        duration_ms=duration_ms,
    )


def _parse_json_object(content: str) -> dict[str, Any]:
    text = content.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("LLM response is not a JSON object")
    return parsed


def extract_structured_with_optional_llm(
    raw_text: str,
    settings: Settings,
    *,
    use_llm: bool = False,
    title: str = "",
    authors: str = "",
    year: int | None = None,
    venue: str = "",
    url: str = "",
    tags: list[str] | None = None,
) -> ExtractedPaper:
    """Run offline NLP extraction, or optionally enrich via OpenAI-compatible LLM API with safe fallback."""
    offline_result = extract_structured_offline(
        raw_text,
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        url=url,
        tags=tags,
    )
    if not use_llm:
        return offline_result
    if not settings.llm_enabled:
        offline_result.fallback_reason = "LLM API не настроен в .env; выполнен локальный офлайн-разбор."
        return offline_result

    started = time.perf_counter()
    endpoint = settings.llm_base_url.rstrip("/") + "/chat/completions"
    system_prompt = (
        "Ты научный ассистент. Извлеки из фрагмента научной статьи структурированную карточку "
        "строго в формате JSON с ключами: title, authors, year (int или null), venue, objective, "
        "method, datasets, metrics, strengths, limitations, key_quotes (массив до 2 коротких цитат "
        "из оригинала), tags (массив 3-6 тегов на английском в нижнем регистре). Пиши кратко и по делу."
    )
    user_payload = (
        f"Title hint: {title}\nAuthors hint: {authors}\nYear hint: {year}\nVenue hint: {venue}\n\n"
        f"Paper text:\n{raw_text[:12000]}"
    )

    try:
        with httpx.Client(timeout=settings.llm_timeout_sec) as client:
            resp = client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.llm_model,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_payload},
                    ],
                },
            )
            resp.raise_for_status()
            body = resp.json()
            message_text = body["choices"][0]["message"]["content"]
            parsed = _parse_json_object(message_text)
    except Exception as exc:
        # Never leak API keys or raw headers in error messages.
        offline_result.fallback_reason = f"LLM недоступен ({exc.__class__.__name__}); выполнен локальный офлайн-разбор."
        return offline_result

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    parsed_year = parsed.get("year")
    try:
        resolved_year = int(parsed_year) if parsed_year not in (None, "") else offline_result.year
    except (TypeError, ValueError):
        resolved_year = offline_result.year

    raw_quotes = parsed.get("key_quotes")
    quotes = [str(q).strip() for q in raw_quotes if str(q).strip()][:3] if isinstance(raw_quotes, list) else []
    raw_tags = parsed.get("tags")
    llm_tags = [str(t).strip().lower() for t in raw_tags if str(t).strip()][:7] if isinstance(raw_tags, list) else []

    return ExtractedPaper(
        title=str(parsed.get("title") or offline_result.title).strip(),
        authors=str(parsed.get("authors") or offline_result.authors).strip(),
        year=resolved_year,
        venue=str(parsed.get("venue") or offline_result.venue).strip(),
        url=offline_result.url,
        objective=str(parsed.get("objective") or offline_result.objective).strip(),
        method=str(parsed.get("method") or offline_result.method).strip(),
        datasets=str(parsed.get("datasets") or offline_result.datasets).strip(),
        metrics=str(parsed.get("metrics") or offline_result.metrics).strip(),
        strengths=str(parsed.get("strengths") or offline_result.strengths).strip(),
        limitations=str(parsed.get("limitations") or offline_result.limitations).strip(),
        key_quotes=quotes or offline_result.key_quotes,
        tags=llm_tags or offline_result.tags,
        extractor_mode="llm",
        model_name=settings.llm_model,
        duration_ms=duration_ms,
    )
