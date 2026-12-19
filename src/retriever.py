from __future__ import annotations

import re
from rank_bm25 import BM25Okapi

from src.ingest import Article

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does",
    "for", "from", "get", "have", "how", "i", "if", "in", "is", "it", "me", "my",
    "of", "on", "or", "per", "the", "this", "to", "what", "when", "where", "which",
    "who", "will", "with", "you", "your", "hearth", "fibre",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in STOPWORDS]


class HybridRetriever:
    """In-memory BM25 retriever with stopword filtering, title boost, and 35% score cutoff."""

    def __init__(self, articles: list[Article]) -> None:
        self.articles = articles
        corpus = [_tokenize(f"{a.title} {a.title} {a.body}") for a in articles]
        self.bm25 = BM25Okapi(corpus)

    def retrieve(self, query: str, top_k: int = 6) -> list[Article]:
        tokens = _tokenize(query)
        if not tokens:
            return []

        scores = self.bm25.get_scores(tokens)
        top_score = float(max(scores)) if len(scores) > 0 else 0.0
        if top_score <= 0.0:
            return []

        threshold = 0.35 * top_score
        candidates: list[tuple[float, int, Article]] = []
        for score, article in zip(scores, self.articles):
            s = float(score)
            if s >= threshold and s > 0.0:
                # Use last_updated only as a tie-breaker between near-equal scores
                candidates.append((round(s, 3), article.last_updated.toordinal(), article))

        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [article for _, _, article in candidates[:top_k]]
