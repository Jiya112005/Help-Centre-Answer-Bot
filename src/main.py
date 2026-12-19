from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

from src.generator import AnswerResult, QueryCache
from src.ingest import load_articles
from src.pipeline import answer
from src.retriever import HybridRetriever

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "ml3-help-centre-answer-bot"
OUTPUT_DIR = BASE_DIR / "outputs"


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(int(len(sorted_vals) * pct), len(sorted_vals) - 1)
    return round(sorted_vals[idx], 2)


def run_batch() -> None:
    load_dotenv(BASE_DIR / ".env")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    articles = load_articles(DATA_DIR / "articles")
    retriever = HybridRetriever(articles)
    cache = QueryCache()

    checkpoint_path = OUTPUT_DIR / "checkpoint.jsonl"
    completed: dict[str, AnswerResult] = {}
    if checkpoint_path.exists():
        for line in checkpoint_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = AnswerResult.model_validate_json(line)
                completed[item.question_id] = item

    with (DATA_DIR / "questions.csv").open("r", encoding="utf-8", newline="") as f:
        questions = list(csv.DictReader(f))

    results: list[AnswerResult] = []
    with checkpoint_path.open("a", encoding="utf-8") as cp_file:
        for row in questions:
            qid = row["id"]
            qtext = row["question"]
            if qid in completed:
                results.append(completed[qid])
                continue

            validated, _ = answer(qtext, retriever=retriever, cache=cache, question_id=qid)
            cp_file.write(validated.model_dump_json() + "\n")
            cp_file.flush()
            results.append(validated)

    answers_path = OUTPUT_DIR / "answers.csv"
    with answers_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "answer", "article_ids"])
        for r in results:
            writer.writerow([r.question_id, r.answer, ";".join(r.cited_article_ids)])

    reason_counts = Counter(r.reason for r in results)
    citation_counts = Counter(cid for r in results for cid in r.cited_article_ids)
    answered_count = sum(1 for r in results if r.status == "answered")
    cannot_answer_count = len(results) - answered_count
    latencies = sorted(r.latency_ms for r in results)

    summary = {
        "total_questions": len(results),
        "answered": answered_count,
        "cannot_answer": cannot_answer_count,
        "reasons": dict(reason_counts),
        "article_citations": dict(citation_counts.most_common()),
        "p50_latency_ms": _percentile(latencies, 0.50),
        "p95_latency_ms": _percentile(latencies, 0.95),
    }
    (OUTPUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run_batch()
