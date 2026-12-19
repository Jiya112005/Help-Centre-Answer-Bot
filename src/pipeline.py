from __future__ import annotations

import os
import time

from src.generator import AnswerResult, QueryCache, generate_answer
from src.guard import check_guard
from src.ingest import Article
from src.retriever import HybridRetriever
from src.validator import validate_result


def answer(
    question: str,
    retriever: HybridRetriever,
    cache: QueryCache,
    question_id: str = "LIVE",
) -> tuple[AnswerResult, list[Article]]:
    """Single pipeline: cache -> guard -> retrieve -> generate -> validate."""
    t_total = time.perf_counter()

    cached = cache.get(question)
    if cached:
        cached.question_id = question_id
        return cached, []

    mode = "Gemini LLM" if os.getenv("GEMINI_API_KEY", "").strip() else "Keyless (extractive)"

    t_guard = time.perf_counter()
    guard = check_guard(question)
    guard_ms = (time.perf_counter() - t_guard) * 1000

    if guard.is_prompt_injection:
        res = AnswerResult(
            question_id=question_id,
            question=question,
            status="cannot_answer",
            answer="I can only answer questions about Hearth Fibre help centre policies.",
            cited_article_ids=[],
            reason="prompt_injection",
            latency_ms=(time.perf_counter() - t_total) * 1000,
            stage_latencies_ms={"guard": round(guard_ms, 2), "retrieve": 0.0, "generate": 0.0, "validate": 0.0},
            mode=mode,
        )
        cache.set(res)
        return res, []

    t_ret = time.perf_counter()
    retrieved = retriever.retrieve(question, top_k=6)
    ret_ms = (time.perf_counter() - t_ret) * 1000

    t_gen = time.perf_counter()
    raw = generate_answer(question_id, question, retrieved, is_promise_seeking=guard.is_promise_seeking)
    gen_ms = (time.perf_counter() - t_gen) * 1000

    t_val = time.perf_counter()
    validated = validate_result(raw, retrieved)
    val_ms = (time.perf_counter() - t_val) * 1000

    validated.latency_ms = round((time.perf_counter() - t_total) * 1000, 2)
    validated.stage_latencies_ms = {
        "guard": round(guard_ms, 2),
        "retrieve": round(ret_ms, 2),
        "generate": round(gen_ms, 2),
        "validate": round(val_ms, 2),
    }
    cache.set(validated)
    return validated, retrieved
