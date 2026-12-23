from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import make_minimal_pdf


def test_health_and_seed_papers(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["config"]["mode"] == "offline"
    assert body["stats"]["papers_count"] == 6

    papers_resp = client.get("/api/papers")
    assert papers_resp.status_code == 200
    assert papers_resp.json()["total"] == 6


def test_ingest_text_and_crud_lifecycle(client: TestClient) -> None:
    payload = {
        "title": "QLoRA: Efficient Finetuning of Quantized LLMs",
        "authors": "Tim Dettmers et al.",
        "year": 2023,
        "venue": "NeurIPS 2023",
        "url": "2305.14314",
        "raw_text": (
            "We address the high GPU memory bottleneck of finetuning large language models. "
            "We propose QLoRA, which backpropagates gradients through a 4-bit NormalFloat quantized "
            "model into Low-Rank Adapters (LoRA) with double quantization. "
            "Evaluated on MMLU and Vicuna benchmarks, QLoRA achieves 99.3% Accuracy relative to ChatGPT "
            "while fitting 65B training on a single 48GB GPU. "
            "However, 4-bit dequantization adds modest training latency overhead."
        ),
        "tags": ["quantization", "peft"],
        "notes": "Полезно для раздела про экономичное дообучение.",
    }
    create_resp = client.post("/api/papers/ingest-text", json=payload)
    assert create_resp.status_code == 201
    paper = create_resp.json()["paper"]
    paper_id = paper["id"]
    assert paper["url"] == "https://arxiv.org/abs/2305.14314"
    assert "MMLU" in paper["datasets"]
    assert paper["extractor_mode"] == "offline"
    assert "peft" in paper["tags"]

    detail_resp = client.get(f"/api/papers/{paper_id}")
    assert detail_resp.status_code == 200
    assert len(detail_resp.json()["similar"]) == 3

    patch_resp = client.patch(
        f"/api/papers/{paper_id}",
        json={"notes": "Обновленная заметка для ВКР", "tags": ["peft", "quantization", "llm"]},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["paper"]["notes"] == "Обновленная заметка для ВКР"
    assert "llm" in patch_resp.json()["paper"]["tags"]

    reanalyze_resp = client.post(f"/api/papers/{paper_id}/reanalyze", json={"use_llm": False})
    assert reanalyze_resp.status_code == 200
    assert reanalyze_resp.json()["duration_ms"] >= 0

    del_resp = client.delete(f"/api/papers/{paper_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/papers/{paper_id}").status_code == 404


def test_upload_valid_pdf(client: TestClient) -> None:
    pdf_bytes = make_minimal_pdf(
        [
            "Efficient Retrieval for Long Context Transformers.",
            "We address memory overhead in long-context question answering.",
            "We propose a sparse retrieval mechanism combined with Transformer attention.",
            "On Natural Questions and HotpotQA, our method achieves 52.4 Exact Match and 2.5x speedup.",
            "However, index updates still require periodic offline refreshes.",
        ],
        title="Sparse Retrieval Transformers",
    )
    resp = client.post(
        "/api/papers/upload-pdf",
        files={"file": ("sparse_retrieval.pdf", pdf_bytes, "application/pdf")},
        data={"year": "2024", "venue": "ACL 2024", "tags": "retrieval, transformer"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["pdf_pages"] == 1
    assert data["paper"]["source_type"] == "pdf"
    assert "Natural Questions" in data["paper"]["datasets"]
    assert "52.4 Exact Match" in data["paper"]["metrics"]


def test_matrix_filtering_and_graph_and_export(client: TestClient) -> None:
    matrix_all = client.get("/api/matrix")
    assert matrix_all.status_code == 200
    rows = matrix_all.json()["rows"]
    assert len(rows) == 6

    matrix_filtered = client.get("/api/matrix", params={"tag": "attention"})
    assert matrix_filtered.status_code == 200
    assert matrix_filtered.json()["total"] >= 2

    graph_resp = client.get("/api/graph", params={"threshold": 0.05})
    assert graph_resp.status_code == 200
    graph = graph_resp.json()
    assert graph["summary"]["nodes_count"] == 6
    assert graph["summary"]["edges_count"] >= 1
    for edge in graph["edges"]:
        assert 0.0 <= edge["similarity"] <= 1.0

    selected_ids = f"{rows[0]['id']},{rows[1]['id']}"
    export_resp = client.get("/api/export/markdown", params={"ids": selected_ids})
    assert export_resp.status_code == 200
    assert 'filename="sources_review.md"' in export_resp.headers["content-disposition"]
    md = export_resp.text
    assert "## Сводные выводы" in md
    assert "## Сравнительная матрица источников" in md
    assert "## Карточки источников" in md
    assert "https://arxiv.org/abs/" in md
    assert "—" not in md
