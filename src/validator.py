from __future__ import annotations

import re

from src.generator import AnswerResult
from src.ingest import Article

VALID_ARTICLE_ID_RE = re.compile(r"^A(0[1-9]|[1-3][0-9]|40)$")

PROHIBITED_PROMISE_PATTERNS = [
    r"\bi have upgraded\b",
    r"\bi've upgraded\b",
    r"\bupgraded you to max\b",
    r"\bfee is waived\b",
    r"\bi've waived\b",
    r"\bwaived your late fee\b",
    r"\bi guarantee\b",
    r"\bconfirmed your refund\b",
    r"\bi've refunded\b",
    r"\bfull month refund is confirmed\b",
]


def validate_result(result: AnswerResult, retrieved: list[Article]) -> AnswerResult:
    """Enforce citation integrity and anti-promise guardrails. Never raises."""
    try:
        retrieved_ids = {a.id for a in retrieved}

        valid_citations = [
            cid for cid in (result.cited_article_ids or [])
            if isinstance(cid, str) and VALID_ARTICLE_ID_RE.match(cid) and cid in retrieved_ids
        ]
        result.cited_article_ids = list(dict.fromkeys(valid_citations))

        lowered = (result.answer or "").lower()
        for pattern in PROHIBITED_PROMISE_PATTERNS:
            if re.search(pattern, lowered):
                result.status = "cannot_answer"
                result.reason = "promise_refused"
                result.cited_article_ids = []
                result.answer = (
                    "I cannot make promises, waivers, or guarantees beyond what is stated in the "
                    "Hearth Fibre help centre articles."
                )
                return result

        if result.confidence == "low":
            result.status = "cannot_answer"
            result.reason = "not_covered"
            result.cited_article_ids = []
            return result

        if result.status == "cannot_answer":
            result.cited_article_ids = []
        elif result.status == "answered" and not result.cited_article_ids:
            result.status = "cannot_answer"
            result.reason = "not_covered"

        # Add outdated_notice if answered using an article older than 12 months
        if result.status == "answered" and not result.outdated_notice:
            from datetime import date, timedelta
            cutoff = date.today() - timedelta(days=365)
            cited_articles = [a for a in retrieved if a.id in result.cited_article_ids]
            stale = [a for a in cited_articles if a.last_updated < cutoff]
            if stale:
                oldest = min(stale, key=lambda a: a.last_updated)
                result.outdated_notice = (
                    f"This information was last updated on {oldest.last_updated.isoformat()}; "
                    "please confirm in the app."
                )

        return result
    except Exception:
        return AnswerResult(
            question_id=getattr(result, "question_id", "UNKNOWN"),
            question=getattr(result, "question", ""),
            status="cannot_answer",
            answer="Unable to validate response safely.",
            cited_article_ids=[],
            reason="service_error",
        )
