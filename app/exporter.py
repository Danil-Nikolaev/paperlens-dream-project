from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any


def _escape_md_cell(value: str) -> str:
    return " ".join(str(value or "").replace("|", "/").splitlines()).strip()


def render_sources_review_markdown(
    papers: list[dict[str, Any]],
    review_title: str = "Обзор источников (PaperLens)",
) -> str:
    """Render a literature review in Markdown: executive summary first, then structured cards."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not papers:
        return f"# {review_title}\n\nДата выгрузки: {now_str}\n\nВ выборке пока нет статей.\n"

    years = [int(p["year"]) for p in papers if p.get("year")]
    year_span = f"{min(years)}-{max(years)}" if years else "не указаны"

    tag_counts = Counter(tag for p in papers for tag in (p.get("tags") or []))
    top_tags = ", ".join(f"`{t}` ({c})" for t, c in tag_counts.most_common(6)) or "не заданы"

    dataset_counts: Counter[str] = Counter()
    for p in papers:
        for ds in str(p.get("datasets", "")).split(","):
            clean = ds.strip()
            if clean and not clean.lower().startswith("не выделены"):
                dataset_counts[clean] += 1
    top_datasets = ", ".join(ds for ds, _ in dataset_counts.most_common(6)) or "разнородные наборы данных"

    lines: list[str] = [
        f"# {review_title}",
        "",
        f"Дата выгрузки: {now_str} | Источников в выборке: {len(papers)} | Годы публикаций: {year_span}",
        "",
        "## Сводные выводы",
        "",
        f"- В подборку вошли {len(papers)} работ(ы) за период {year_span}.",
        f"- Основные темы и направления: {top_tags}.",
        f"- Часто используемые датасеты и бенчмарки: {top_datasets}.",
        "- Ключевые инженерные компромиссы, которые повторяются в источниках: баланс между качеством генерации, расходом памяти GPU, длиной контекста и стабильностью работы внешних инструментов (ретривера или API).",
        "",
        "## Сравнительная матрица источников",
        "",
        "| # | Статья | Год | Метод / архитектура | Датасеты | Метрики |",
        "| --- | --- | --- | --- | --- | --- |",
    ]

    for idx, p in enumerate(papers, start=1):
        title_text = _escape_md_cell(str(p.get("title", "")))
        url = str(p.get("url", "")).strip()
        title_cell = f"[{title_text}]({url})" if url else title_text
        year_cell = str(p.get("year") or "n/a")
        method_cell = _escape_md_cell(str(p.get("method", "")))[:140]
        datasets_cell = _escape_md_cell(str(p.get("datasets", "")))[:100]
        metrics_cell = _escape_md_cell(str(p.get("metrics", "")))[:110]
        lines.append(
            f"| {idx} | {title_cell} | {year_cell} | {method_cell} | {datasets_cell} | {metrics_cell} |"
        )

    lines.extend(["", "## Карточки источников", ""])

    for idx, p in enumerate(papers, start=1):
        year_label = f" ({p['year']})" if p.get("year") else ""
        lines.append(f"### {idx}. {p['title']}{year_label}")
        lines.append("")
        meta_parts = []
        if p.get("authors"):
            meta_parts.append(f"**Авторы:** {p['authors']}")
        if p.get("venue"):
            meta_parts.append(f"**Площадка:** {p['venue']}")
        if p.get("url"):
            meta_parts.append(f"**Ссылка:** {p['url']}")
        if meta_parts:
            lines.append(" | ".join(meta_parts))
            lines.append("")

        lines.append(f"- **Цель:** {p.get('objective') or 'не указана'}")
        lines.append(f"- **Метод и архитектура:** {p.get('method') or 'не указаны'}")
        lines.append(f"- **Датасеты:** {p.get('datasets') or 'не указаны'}")
        lines.append(f"- **Метрики и результаты:** {p.get('metrics') or 'не указаны'}")
        lines.append(f"- **Сильные стороны:** {p.get('strengths') or 'не указаны'}")
        lines.append(f"- **Ограничения:** {p.get('limitations') or 'не указаны'}")

        tags = p.get("tags") or []
        if tags:
            lines.append(f"- **Теги:** {', '.join(f'`{t}`' for t in tags)}")

        quotes = p.get("key_quotes") or []
        if quotes:
            lines.append("- **Ключевые цитаты:**")
            for quote in quotes:
                lines.append(f"  > {quote}")

        if p.get("notes"):
            lines.append(f"- **Личные заметки:** {p['notes']}")

        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
