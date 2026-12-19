from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import streamlit as st
from dotenv import load_dotenv

from src.generator import QueryCache
from src.ingest import load_articles
from src.pipeline import answer
from src.retriever import HybridRetriever

DATA_DIR = BASE_DIR / "ml3-help-centre-answer-bot"
OUTPUT_DIR = BASE_DIR / "outputs"

load_dotenv(BASE_DIR / ".env")

st.set_page_config(page_title="Hearth Fibre Answer Bot", page_icon="📡", layout="wide")
st.title("📡 Hearth Fibre Help Centre Answer Bot")
st.caption('Core Principle: "A wrong answer given confidently is worse than \'I don\'t know\'."')

mode_label = "Mode: Gemini LLM" if os.getenv("GEMINI_API_KEY", "").strip() else "Mode: Keyless (extractive)"
st.info(mode_label)


@st.cache_resource
def init_pipeline():
    articles = load_articles(DATA_DIR / "articles")
    retriever = HybridRetriever(articles)
    cache = QueryCache()
    return articles, retriever, cache


articles, retriever, cache = init_pipeline()

with st.sidebar:
    st.header("Knowledge Base")
    st.metric("Loaded Articles", len(articles))
    superseded = [a.id for a in articles if a.is_superseded]
    st.write(f"Superseded (tagged): {', '.join(superseded)}")

    summary_path = OUTPUT_DIR / "summary.json"
    if summary_path.exists():
        st.divider()
        st.subheader("Last Batch Summary")
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        st.metric("Answered", summary.get("answered", 0))
        st.metric("Cannot Answer", summary.get("cannot_answer", 0))

query = st.text_input("Ask a customer question:", placeholder="e.g., How much is the 300 Mbps plan?")

if query:
    result, retrieved = answer(query, retriever=retriever, cache=cache, question_id="LIVE")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Status", result.status)
    col2.metric("Reason", result.reason)
    col3.metric("Cache Hit", "Yes" if result.cache_hit else "No")
    col4.metric("Latency", f"{result.latency_ms:.1f} ms")

    if result.stage_latencies_ms:
        stages = " | ".join(f"{k}: {v:.1f} ms" for k, v in result.stage_latencies_ms.items())
        st.caption(f"Stage latencies: {stages}")

    if result.status == "answered":
        st.success(result.answer)
        if result.outdated_notice:
            st.warning(result.outdated_notice)
    else:
        st.warning(result.answer)

    st.write("**Cited Articles:**", ", ".join(result.cited_article_ids) if result.cited_article_ids else "None")

    with st.expander("Retrieved Context (Top 6)"):
        if not retrieved:
            st.write("No articles retrieved.")
        for a in retrieved:
            tag = f" *(Superseded by {a.superseded_by})*" if a.is_superseded else ""
            st.markdown(f"**[{a.id}] {a.title}** *(Last updated: {a.last_updated})*{tag}")
            st.text(a.body)
