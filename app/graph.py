from __future__ import annotations

from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

CUSTOM_STOP_WORDS = {
    # Common English filler + Russian stopwords so TF-IDF focuses on technical terms
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "been", "into", "over", "than", "also", "such", "which",
    "while", "when", "where", "their", "they", "these", "those", "both",
    "our", "we", "can", "more", "most", "much", "very", "only", "new", "use",
    "using", "used", "based", "show", "shows", "propose", "proposed", "paper",
    "model", "models", "method", "methods", "approach", "task", "tasks",
    "что", "как", "для", "при", "или", "без", "под", "над", "про", "это",
    "его", "они", "так", "уже", "все", "всех", "более", "между", "через",
    "чтобы", "может", "могут", "также", "однако", "вместо",
}


def _paper_document(paper: dict[str, Any]) -> str:
    tags = " ".join(paper.get("tags") or [])
    parts = [
        str(paper.get("title", "")),
        str(paper.get("title", "")),
        str(paper.get("datasets", "")),
        str(paper.get("metrics", "")),
        tags,
        tags,
        tags,
        str(paper.get("raw_text", ""))[:4000],
    ]
    return " ".join(p for p in parts if p).strip()


def _short_title(title: str) -> str:
    clean = title.strip()
    if ":" in clean:
        prefix = clean.split(":", 1)[0].strip()
        if 3 <= len(prefix) <= 24:
            return prefix
    if len(clean) <= 24:
        return clean
    words = clean.split()
    acc = ""
    for word in words:
        candidate = f"{acc} {word}".strip()
        if len(candidate) > 21:
            break
        acc = candidate
    return (acc or clean[:21]).rstrip(" ,;:-") + "..."


def _compute_similarity_matrix(papers: list[dict[str, Any]]) -> list[list[float]]:
    n = len(papers)
    if n == 0:
        return []
    if n == 1:
        return [[1.0]]
    docs = [_paper_document(p) for p in papers]
    try:
        vectorizer = TfidfVectorizer(
            stop_words=sorted(CUSTOM_STOP_WORDS),
            ngram_range=(1, 1),
            max_features=1200,
            token_pattern=r"(?u)\b[a-zA-Zа-яА-ЯёЁ][a-zA-Zа-яА-ЯёЁ0-9-]{1,}\b",
        )
        tfidf = vectorizer.fit_transform(docs)
        sim = cosine_similarity(tfidf)
        return [[float(sim[i, j]) for j in range(n)] for i in range(n)]
    except ValueError:
        return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]


def build_similarity_graph(
    papers: list[dict[str, Any]],
    threshold: float = 0.06,
) -> dict[str, Any]:
    """Build nodes and TF-IDF cosine similarity + shared-tag edges for browser visualization."""
    sim_matrix = _compute_similarity_matrix(papers)
    nodes: list[dict[str, Any]] = []
    for p in papers:
        tags = list(p.get("tags") or [])
        nodes.append(
            {
                "id": int(p["id"]),
                "title": p["title"],
                "short_title": _short_title(str(p["title"])),
                "year": p.get("year"),
                "venue": p.get("venue", ""),
                "primary_tag": tags[0] if tags else "research",
                "tags": tags,
                "source_type": p.get("source_type", "text"),
            }
        )

    edges: list[dict[str, Any]] = []
    n = len(papers)
    for i in range(n):
        tags_i = set(papers[i].get("tags") or [])
        for j in range(i + 1, n):
            score = round(sim_matrix[i][j], 4)
            tags_j = set(papers[j].get("tags") or [])
            shared = sorted(tags_i & tags_j)
            if score >= threshold or len(shared) >= 2:
                edges.append(
                    {
                        "source": int(papers[i]["id"]),
                        "target": int(papers[j]["id"]),
                        "similarity": score,
                        "shared_tags": shared,
                    }
                )

    edges.sort(key=lambda e: e["similarity"], reverse=True)
    return {
        "threshold": threshold,
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "nodes_count": len(nodes),
            "edges_count": len(edges),
            "max_similarity": edges[0]["similarity"] if edges else 0.0,
        },
    }


def find_similar_papers(
    papers: list[dict[str, Any]],
    target_id: int,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    sim_matrix = _compute_similarity_matrix(papers)
    idx_map = {int(p["id"]): idx for idx, p in enumerate(papers)}
    if target_id not in idx_map:
        return []
    t_idx = idx_map[target_id]
    target_tags = set(papers[t_idx].get("tags") or [])

    scored: list[dict[str, Any]] = []
    for idx, paper in enumerate(papers):
        if idx == t_idx:
            continue
        shared = sorted(target_tags & set(paper.get("tags") or []))
        scored.append(
            {
                "id": int(paper["id"]),
                "title": paper["title"],
                "year": paper.get("year"),
                "similarity": round(sim_matrix[t_idx][idx], 4),
                "shared_tags": shared,
            }
        )
    scored.sort(key=lambda item: (item["similarity"], len(item["shared_tags"])), reverse=True)
    return scored[:top_k]
