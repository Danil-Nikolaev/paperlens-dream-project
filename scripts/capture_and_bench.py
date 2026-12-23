from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.conftest import make_minimal_pdf  # noqa: E402

CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ASSETS_DIR = ROOT / "docs" / "assets"
BENCH_PATH = ROOT / "docs" / "benchmarks.json"
PORT = 8765
BASE_URL = f"http://127.0.0.1:{PORT}"


def wait_for_health(timeout_sec: float = 15.0) -> tuple[float, dict]:
    t0 = time.perf_counter()
    deadline = t0 + timeout_sec
    while time.perf_counter() < deadline:
        try:
            resp = httpx.get(f"{BASE_URL}/api/health", timeout=1.5)
            if resp.status_code == 200:
                return round((time.perf_counter() - t0) * 1000.0, 1), resp.json()
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("FastAPI server did not become healthy in time")


def run_benchmarks() -> dict:
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        # 1. Text ingest latency
        t0 = time.perf_counter()
        ingest_resp = client.post(
            "/api/papers/ingest-text",
            json={
                "title": "QLoRA: Efficient Finetuning of Quantized LLMs",
                "authors": "Tim Dettmers, Artidoro Pagnoni, Ari Holtzman, Luke Zettlemoyer",
                "year": 2023,
                "venue": "NeurIPS 2023",
                "url": "2305.14314",
                "raw_text": (
                    "We address the high GPU memory bottleneck of finetuning large language models. "
                    "We propose QLoRA, which backpropagates gradients through a 4-bit NormalFloat quantized "
                    "model into Low-Rank Adapters (LoRA) with double quantization and paged optimizers. "
                    "Evaluated on MMLU and Vicuna benchmarks, QLoRA achieves 99.3% Accuracy relative to ChatGPT "
                    "on a single 48GB GPU. However, 4-bit dequantization adds slight throughput overhead."
                ),
                "tags": ["peft", "quantization", "llm"],
            },
        )
        ingest_resp.raise_for_status()
        text_ingest_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        text_paper_id = ingest_resp.json()["paper"]["id"]
        client.delete(f"/api/papers/{text_paper_id}").raise_for_status()

        # 2. PDF upload + extraction latency
        pdf_bytes = make_minimal_pdf(
            [
                "Benchmarking Sparse Retrieval for Knowledge-Intensive NLP.",
                "We address memory and latency bottlenecks in dense passage retrieval.",
                "We propose a hybrid BM25 and dense vector retriever integrated with Transformer decoders.",
                "On Natural Questions, TriviaQA, and MS MARCO, the model achieves 51.2 Exact Match and 2.4x speedup.",
                "However, maintaining two indices increases storage complexity.",
            ],
            title="Sparse Hybrid Retrieval",
        )
        t0 = time.perf_counter()
        pdf_resp = client.post(
            "/api/papers/upload-pdf",
            files={"file": ("bench_paper.pdf", pdf_bytes, "application/pdf")},
            data={"year": "2024", "venue": "ACL 2024"},
        )
        pdf_resp.raise_for_status()
        pdf_ingest_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        pdf_paper_id = pdf_resp.json()["paper"]["id"]
        client.delete(f"/api/papers/{pdf_paper_id}").raise_for_status()

        # 3. Graph build latency (avg over 10 runs)
        graph_times = []
        for _ in range(10):
            t0 = time.perf_counter()
            g = client.get("/api/graph", params={"threshold": 0.06})
            g.raise_for_status()
            graph_times.append((time.perf_counter() - t0) * 1000.0)
        graph_avg_ms = round(sum(graph_times) / len(graph_times), 2)
        graph_summary = g.json()["summary"]

        # 4. Markdown export latency (avg over 10 runs)
        export_times = []
        for _ in range(10):
            t0 = time.perf_counter()
            e = client.get("/api/export/markdown")
            e.raise_for_status()
            export_times.append((time.perf_counter() - t0) * 1000.0)
        export_avg_ms = round(sum(export_times) / len(export_times), 2)
        export_bytes = len(e.text.encode("utf-8"))

        health_after = client.get("/api/health").json()

    return {
        "text_ingest_ms": text_ingest_ms,
        "pdf_ingest_ms": pdf_ingest_ms,
        "graph_avg_ms": graph_avg_ms,
        "graph_nodes": graph_summary["nodes_count"],
        "graph_edges": graph_summary["edges_count"],
        "export_avg_ms": export_avg_ms,
        "export_size_bytes": export_bytes,
        "memory_rss_mb": health_after["memory_rss_mb"],
        "db_size_kb": health_after["stats"]["db_size_kb"],
        "papers_count": health_after["stats"]["papers_count"],
    }


def capture_screenshot(url: str, out_path: Path, width: int = 1440, height: int = 920) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        CHROME_BIN,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        "--force-device-scale-factor=2",
        f"--window-size={width},{height}",
        "--virtual-time-budget=3500",
        f"--screenshot={out_path}",
        url,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"Chrome screenshot failed for {url}: {proc.stderr}")


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="paperlens_bench_") as tmp_dir:
        env = os.environ.copy()
        env["PAPERLENS_DB_PATH"] = str(Path(tmp_dir) / "bench.db")
        env["PAPERLENS_LLM_API_KEY"] = ""
        env["PAPERLENS_LLM_BASE_URL"] = ""
        env["PAPERLENS_LLM_MODEL"] = ""

        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(PORT),
                "--log-level",
                "warning",
            ],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            startup_ms, _ = wait_for_health()
            bench = run_benchmarks()
            bench["cold_startup_ms"] = startup_ms
            BENCH_PATH.write_text(json.dumps(bench, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

            capture_screenshot(f"{BASE_URL}/?view=home", ASSETS_DIR / "00_home.png", 1440, 960)
            capture_screenshot(f"{BASE_URL}/?view=library&paper=4", ASSETS_DIR / "01_library.png", 1440, 920)
            capture_screenshot(f"{BASE_URL}/?view=matrix", ASSETS_DIR / "02_matrix.png", 1440, 860)
            capture_screenshot(f"{BASE_URL}/?view=graph", ASSETS_DIR / "03_graph.png", 1440, 860)
            print("Benchmarks:", json.dumps(bench, ensure_ascii=False))
            print("Saved screenshots to", ASSETS_DIR)
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()


if __name__ == "__main__":
    main()
