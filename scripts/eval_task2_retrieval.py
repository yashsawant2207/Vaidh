"""Task 2 Part 1 evaluation: Sparse vs Dense vs Hybrid on Q01–Q10 (Step P2.4).

Fixes and declares the matching rule BEFORE scoring:
- Document-level: exact `document_id` match; deduplicate top-5 by `document_id`.
- Passage-level: same `document_id` AND `text_sha256` AND
  `overlap_chars(retrieved_span, ref_span) / len(ref_span) >= 0.30`.
  Each reference passage is counted at most once.

Uses the exact filters from retrieval_queries.jsonl and the dynamically derived
Q10 petition query (kept fixed across all methods).
Saves artifacts/eval/task2_retrieval.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import EVAL_DIR, RETRIEVAL_QUERIES_PATH, RETRIEVAL_REFS_PATH
from backend.pipelines.task2_search import (
    SEARCH_ENGINE,
    derive_question_from_petition,
    generate_grounded_answer,
)

OVERLAP_THRESHOLD = 0.30


def span_overlap_ratio(a_start: int, a_end: int, r_start: int, r_end: int) -> float:
    inter = max(0, min(a_end, r_end) - max(a_start, r_start))
    r_len = max(1, r_end - r_start)
    return inter / r_len


def score_top5(
    results: list[dict[str, Any]],
    ref_passages: list[dict[str, Any]],
    *,
    k: int = 5,
    overlap_threshold: float = OVERLAP_THRESHOLD,
) -> dict[str, Any]:
    """Compute both passage-level and document-level Recall@5 and MRR@5."""
    # --- Passage-level ---
    top_p = results[:k]
    matched_refs: set[int] = set()
    first_hit_rank_p = 0
    for rank, cand in enumerate(top_p, 1):
        hit_any = False
        for ri, ref in enumerate(ref_passages):
            if ri in matched_refs:
                continue
            if cand["document_id"] != ref["document_id"]:
                continue
            if ref.get("text_sha256") and cand.get("text_sha256") and cand["text_sha256"] != ref["text_sha256"]:
                continue
            ratio = span_overlap_ratio(
                cand["offset_start"], cand["offset_end"],
                ref["offset_start"], ref["offset_end"],
            )
            if ratio >= overlap_threshold:
                matched_refs.add(ri)
                hit_any = True
        if hit_any and first_hit_rank_p == 0:
            first_hit_rank_p = rank

    p_recall = len(matched_refs) / max(1, len(ref_passages))
    p_mrr = (1.0 / first_hit_rank_p) if first_hit_rank_p > 0 else 0.0

    # --- Document-level (deduplicated before taking top-5) ---
    ref_doc_ids = list({r["document_id"] for r in ref_passages})
    seen_docs: list[str] = []
    for cand in results:
        did = cand["document_id"]
        if did not in seen_docs:
            seen_docs.append(did)
        if len(seen_docs) >= k:
            break
    matched_docs = {d for d in seen_docs if d in ref_doc_ids}
    first_hit_rank_d = next((i + 1 for i, d in enumerate(seen_docs) if d in ref_doc_ids), 0)
    d_recall = len(matched_docs) / max(1, len(ref_doc_ids))
    d_mrr = (1.0 / first_hit_rank_d) if first_hit_rank_d > 0 else 0.0

    return {
        "passage_recall@5": round(p_recall, 4),
        "passage_mrr@5": round(p_mrr, 4),
        "passage_first_hit_rank": first_hit_rank_p or None,
        "passage_hits": len(matched_refs),
        "passage_total_refs": len(ref_passages),
        "doc_recall@5": round(d_recall, 4),
        "doc_mrr@5": round(d_mrr, 4),
        "doc_first_hit_rank": first_hit_rank_d or None,
        "top5_doc_ids": seen_docs,
        "top5_passage_ids": [c["passage_id"] for c in top_p],
    }


def load_eval_cases() -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]], dict[str, Any]]:
    queries = [json.loads(l) for l in RETRIEVAL_QUERIES_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    refs_raw = [json.loads(l) for l in RETRIEVAL_REFS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    refs_map = {r["query_id"]: r["relevant_passages"] for r in refs_raw}
    petition_info = derive_question_from_petition("matter-a")
    return queries, refs_map, petition_info


def main() -> None:
    SEARCH_ENGINE.load()
    queries, refs_map, petition_info = load_eval_cases()
    methods = ("sparse", "dense", "hybrid")

    summary: dict[str, dict[str, float]] = {}
    per_method: dict[str, list[dict[str, Any]]] = {m: [] for m in methods}

    for q in queries:
        qid = q["query_id"]
        q_text = petition_info["derived_question"] if q["input_type"] == "petition" else q["question"]
        court = q.get("court")
        date_to = q.get("decision_date_to")
        doc_type = q.get("document_type")
        ref_passages = refs_map[qid]

        for m in methods:
            results, diag = SEARCH_ENGINE.retrieve(
                q_text,
                method=m,
                top_k=20,
                court=court,
                decision_date_to=date_to,
                document_type=doc_type,
            )
            sc = score_top5(results, ref_passages)
            per_method[m].append(
                {
                    "query_id": qid,
                    "input_type": q["input_type"],
                    "question_used": q_text,
                    "filters": {
                        "court": court,
                        "decision_date_to": date_to,
                        "document_type": doc_type,
                    },
                    "filter_diagnostics": diag,
                    **sc,
                }
            )

    for m in methods:
        rows = per_method[m]
        n = len(rows)
        summary[m] = {
            "passage_recall@5": round(sum(r["passage_recall@5"] for r in rows) / n, 4),
            "passage_mrr@5": round(sum(r["passage_mrr@5"] for r in rows) / n, 4),
            "doc_recall@5": round(sum(r["doc_recall@5"] for r in rows) / n, 4),
            "doc_mrr@5": round(sum(r["doc_mrr@5"] for r in rows) / n, 4),
        }

    # Demonstrate grounded answer on Q10 + an out-of-scope abstention check
    q10_res, _ = SEARCH_ENGINE.retrieve(
        petition_info["derived_question"],
        method="hybrid",
        top_k=6,
        court="Supreme Court of India",
    )
    q10_answer = generate_grounded_answer(petition_info["derived_question"], q10_res)

    oos_q = "What is the GST tax rate for imported aerospace lithium batteries in Antarctica?"
    oos_res, _ = SEARCH_ENGINE.retrieve(oos_q, method="hybrid", top_k=5)
    oos_answer = generate_grounded_answer(oos_q, oos_res, min_lexical_overlap=2)

    out = {
        "matching_rule": {
            "passage_level": f"Same document_id + text_sha256 + reference-span overlap >= {OVERLAP_THRESHOLD:.0%}; count each reference once.",
            "document_level": "Exact document_id match; deduplicate before taking top-5.",
            "cutoff_k": 5,
            "hybrid_fusion": "Reciprocal Rank Fusion (RRF, k=60) over top-120 Sparse and top-120 Dense passages.",
        },
        "corpus_coverage": {
            "indexed_records": SEARCH_ENGINE.index_meta.get("indexed_records"),
            "indexed_words": SEARCH_ENGINE.index_meta.get("indexed_words"),
            "passage_count": SEARCH_ENGINE.index_meta.get("passage_count"),
        },
        "petition_q10_derived": petition_info,
        "averages_10_cases": summary,
        "per_method": per_method,
        "demo_q10_grounded_answer": q10_answer,
        "demo_abstention_check": {"question": oos_q, **oos_answer},
    }

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVAL_DIR / "task2_retrieval.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}")
    for m, s in summary.items():
        print(
            f"  {m:7s} | Passage R@5={s['passage_recall@5']:.4f} MRR@5={s['passage_mrr@5']:.4f} "
            f"| Doc R@5={s['doc_recall@5']:.4f} MRR@5={s['doc_mrr@5']:.4f}"
        )


if __name__ == "__main__":
    main()
