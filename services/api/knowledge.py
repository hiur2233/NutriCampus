"""Adapt E's approved JSONL to B's BM25 and closed-citation answer interface."""

import json
from pathlib import Path
import re

from agents import rag
from agents.model import ModelClient

CORPUS = Path(__file__).resolve().parents[2] / "knowledge" / "bm25_corpus_20261203.jsonl"
SOURCE_STATES = ("online_verified", "http_verified_tls_warning")
UNVERIFIED_MENU_FACT = re.compile(
    r"(?:不含|含不含|有没有).{0,8}(?:蛋|奶|花生|麸质|坚果)"
    r"|(?:菜|餐|每份|本校|精确|准确).{0,16}(?:热量|盐含量|钠含量|多少大卡|多少克)"
    r"|(?:钠|盐|热量).{0,5}(?:含量|多少).{0,10}(?:本校|这道菜|这盘菜)"
)


def load_corpus(path=None):
    """Use only approved, scoped rows from the released corpus."""
    try:
        content = (Path(path) if path is not None else CORPUS).read_text(encoding="utf-8-sig")
        rows = [json.loads(line) for line in content.splitlines() if line.strip()]
    except (OSError, ValueError):
        return []

    approved = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if (row.get("review_status") != "approved_for_bm25_with_scope"
                or row.get("professional_approval") is not False
                or row.get("source_access_status") not in SOURCE_STATES):
            continue
        approved.append({
            **row,
            "human_review_status": "approved",
            "verification_status": "online_verified",
            "summary": row.get("text"),
            "source": {"url": row.get("source_url")},
        })
    return approved


def _source_metadata(source, row):
    return {
        **source,
        "source_access_status": row["source_access_status"],
        "professional_approval": row["professional_approval"],
    }


def answer(question, *, client=None):
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
        raise ValueError("请提供 1–500 字的问题")
    if rag.SCOPE.search(question) or UNVERIFIED_MENU_FACT.search(question):
        return rag.answer(question, corpus=[], client=client)
    corpus = load_corpus()
    if not corpus:
        return rag.answer(question, corpus=[], client=client)
    if client is None:
        client = ModelClient()
    if client.ready:
        result = rag.answer(question, corpus=corpus, client=client)
        matched = {row["id"]: row for row in corpus if isinstance(row.get("id"), str)}
        result["sources"] = [_source_metadata(source, matched[source["id"]])
                             for source in result["sources"]]
        return result

    evidence = rag.retrieve(question, corpus)
    if not evidence:
        return rag.answer(question, corpus=[], client=client)
    row = evidence[0]
    source = _source_metadata({
        "id": row["id"], "source_id": row["source_id"], "title": row["title"],
        "url": row["source"]["url"], "scope": row["scope"],
    }, row)
    return {
        "answer": row["summary"], "citations": [row["id"]], "sources": [source],
        "abstained": False, "mode": "rule", "retrieval_mode": "bm25_extract",
    }
