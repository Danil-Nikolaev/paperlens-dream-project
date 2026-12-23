from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.extractor import sanitize_filename
from app.main import create_app


def test_reject_non_pdf_magic_bytes(client: TestClient) -> None:
    resp = client.post(
        "/api/papers/upload-pdf",
        files={"file": ("fake.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert resp.status_code == 400
    assert "%PDF-" in resp.json()["detail"]


def test_reject_wrong_extension(client: TestClient) -> None:
    resp = client.post(
        "/api/papers/upload-pdf",
        files={"file": ("script.exe", b"%PDF-1.4 fake", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_reject_oversized_pdf(client: TestClient) -> None:
    # Fixture limit is 2 MB.
    huge_payload = b"%PDF-1.4\n" + (b"A" * (2 * 1024 * 1024 + 512))
    resp = client.post(
        "/api/papers/upload-pdf",
        files={"file": ("huge.pdf", huge_payload, "application/pdf")},
    )
    assert resp.status_code == 413


def test_filename_sanitization() -> None:
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("bad\x00name;rm -rf.pdf").endswith(".pdf")
    assert "/" not in sanitize_filename("a/b/c.pdf")


def test_health_never_exposes_api_key(tmp_path: Path) -> None:
    secret = "sk-live-secret-do-not-expose-12345"
    settings = Settings(
        db_path=tmp_path / "sec.db",
        max_pdf_mb=5,
        max_pdf_pages=20,
        llm_base_url="https://api.example.invalid/v1",
        llm_api_key=secret,
        llm_model="qwen-demo",
        llm_timeout_sec=5,
    )
    app = create_app(settings)
    c = TestClient(app)
    resp = c.get("/api/health")
    assert resp.status_code == 200
    assert secret not in resp.text
    assert resp.json()["config"]["llm_configured"] is True


def test_no_env_file_with_secrets_committed() -> None:
    root = Path(__file__).resolve().parent.parent
    env_example = (root / ".env.example").read_text(encoding="utf-8")
    assert "sk-" not in env_example
    assert "PAPERLENS_LLM_API_KEY=\n" in env_example
