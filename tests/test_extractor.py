from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.extractor import (
    extract_arxiv_url,
    extract_structured_offline,
    extract_structured_with_optional_llm,
)


def test_arxiv_url_normalization() -> None:
    assert extract_arxiv_url("", "2305.18290") == "https://arxiv.org/abs/2305.18290"
    assert extract_arxiv_url("See arXiv:1706.03762v5 for details") == "https://arxiv.org/abs/1706.03762v5"


def test_offline_extractor_extracts_signals() -> None:
    text = (
        "We study the problem of factual hallucinations in large language models. "
        "We propose a retrieval-augmented Transformer framework with dense vector index lookup. "
        "On Natural Questions and TriviaQA, the approach achieves 48.2 Exact Match and 81.4 F1. "
        "However, latency increases when querying large external indices."
    )
    res = extract_structured_offline(text, title="Test RAG Paper", year=2024)
    assert res.title == "Test RAG Paper"
    assert res.year == 2024
    assert "Natural Questions" in res.datasets
    assert "TriviaQA" in res.datasets
    assert "48.2 Exact Match" in res.metrics
    assert "rag" in res.tags or "retrieval" in res.tags
    assert len(res.key_quotes) >= 1


def test_llm_mode_graceful_fallback_without_leaking_key(tmp_path: Path) -> None:
    secret_key = "sk-test-super-secret-value-999"
    settings = Settings(
        db_path=tmp_path / "fallback.db",
        max_pdf_mb=5,
        max_pdf_pages=20,
        llm_base_url="http://127.0.0.1:1/v1",
        llm_api_key=secret_key,
        llm_model="test-model",
        llm_timeout_sec=3,
    )
    res = extract_structured_with_optional_llm(
        "We propose a lightweight Transformer pruning method evaluated on GLUE achieving 85.1 Accuracy.",
        settings,
        use_llm=True,
        title="Pruning Paper",
    )
    assert res.extractor_mode == "offline"
    assert res.fallback_reason is not None
    assert secret_key not in res.fallback_reason
