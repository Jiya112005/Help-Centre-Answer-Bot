from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    last_updated: date
    body: str
    is_superseded: bool = False
    superseded_by: str | None = None


# Known overlapping-topic pairs where newer articles supersede older ones
SUPERSEDED_MAP: dict[str, str] = {
    "A02": "A01",  # Our plans (2024-02-15) -> Broadband plans and prices (2026-06-02)
    "A29": "A28",  # Vacation mode (2024-04-22) -> Pausing your service (2026-07-01)
    "A09": "A08",  # Installation charges (2025-01-08) -> New connection and installation (2026-05-14)
}


def load_articles(articles_dir: Path) -> list[Article]:
    """Parse all A01-A40 Markdown files and flag superseded articles."""
    articles: list[Article] = []
    for path in sorted(articles_dir.glob("A*.md")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        title = lines[0].lstrip("# ").strip() if lines else path.stem

        id_match = re.search(r"^Article:\s*(A\d+)", text, re.MULTILINE)
        article_id = id_match.group(1) if id_match else path.stem

        date_match = re.search(r"^Last updated:\s*(\d{4}-\d{2}-\d{2})", text, re.MULTILINE)
        updated = date.fromisoformat(date_match.group(1)) if date_match else date(2024, 1, 1)

        body_start = 4 if len(lines) > 4 else len(lines)
        body = "\n".join(lines[body_start:]).strip()

        superseded_by = SUPERSEDED_MAP.get(article_id)
        articles.append(
            Article(
                id=article_id,
                title=title,
                last_updated=updated,
                body=body,
                is_superseded=superseded_by is not None,
                superseded_by=superseded_by,
            )
        )
    return articles
