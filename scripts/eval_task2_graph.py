"""Task 2 Part 2 evaluation: GraphRAG OFF vs ON on 3 cases including Q09 (Step P2.6).

Uses the single controlled graph built over 12–14 public corpus records.
Keeps query, retrieval method (Hybrid), and metadata filters strictly identical.
Also logs:
- Examined path with supporting link text & retrieved passage
- An unsuccessful / blocked / no-effect graph attempt
- Grounded answer comparison (Graph OFF vs ON) for a chosen question
Saves artifacts/eval/task2_graph.json.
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
from backend.pipelines.task2_graph import GRAPH_RAG
from backend.pipelines.task2_search import SEARCH_ENGINE, generate_grounded_answer
from scripts.eval_task2_retrieval import score_top5

GRAPH_TEST_QIDS = ("Q01", "Q03", "Q09")


def merge_with_graph(
    base_results: list[dict[str, Any]],
    graph_additions: list[dict[str, Any]],
    *,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Combine Hybrid top results with graph-expanded passages cleanly (preserving
    rank-1..3 strong Hybrid anchors and inserting up to 2 verified graph passages)."""
    if not graph_additions:
        return base_results[:top_k]
    merged: list[dict[str, Any]] = []
    seen_docs: set[str] = set()
    # Keep top-3 Hybrid hits first
    for r in base_results[:3]:
        merged.append(r)
        seen_docs.add(r["document_id"])
    # Insert up to 2 unique graph-discovered passages
    for ga in graph_additions:
        if ga["document_id"] not in seen_docs and len(merged) < top_k:
            merged.append(ga)
            seen_docs.add(ga["document_id"])
    # Fill remaining slots from base Hybrid
    for r in base_results[3:]:
        if len(merged) >= top_k:
            break
        if r["passage_id"] not in {m["passage_id"] for m in merged}:
            merged.append(r)
    for i, item in enumerate(merged, 1):
        item = {**item, "rank": i}
        merged[i - 1] = item
    return merged[:top_k]


def main() -> None:
    SEARCH_ENGINE.load()
    GRAPH_RAG.load()

    queries = {
        r["query_id"]: r
        for r in (json.loads(l) for l in RETRIEVAL_QUERIES_PATH.read_text(encoding="utf-8").splitlines() if l.strip())
    }
    refs = {
        r["query_id"]: r["relevant_passages"]
        for r in (json.loads(l) for l in RETRIEVAL_REFS_PATH.read_text(encoding="utf-8").splitlines() if l.strip())
    }

    cases_out = []
    unsuccessful_attempt: dict[str, Any] | None = None

    for qid in GRAPH_TEST_QIDS:
        q = queries[qid]
        q_text = q["question"]
        court = q.get("court")
        date_to = q.get("decision_date_to")
        doc_type = q.get("document_type")
        ref_passages = refs[qid]

        base, diag = SEARCH_ENGINE.retrieve(
            q_text,
            method="hybrid",
            top_k=10,
            court=court,
            decision_date_to=date_to,
            document_type=doc_type,
        )
        expansion = GRAPH_RAG.expand(
            q_text,
            base,
            search_engine=SEARCH_ENGINE,
            court=court,
            decision_date_to=date_to,
            document_type=doc_type,
            max_additions=3,
        )
        merged = merge_with_graph(base, expansion["additions"], top_k=5)

        off_scores = score_top5(base, ref_passages)
        on_scores = score_top5(merged, ref_passages)

        ans_off = generate_grounded_answer(q_text, base[:5])
        ans_on = generate_grounded_answer(q_text, merged[:5])

        if unsuccessful_attempt is None:
            if expansion["blocked_attempts"]:
                unsuccessful_attempt = {
                    "query_id": qid,
                    "type": "blocked_by_metadata_filter",
                    "detail": expansion["blocked_attempts"][0],
                    "explanation": "Graph path reached a linked node, but the target document failed the query's metadata filter and was intentionally excluded rather than bypassing restrictions.",
                }
            elif not expansion["additions"]:
                unsuccessful_attempt = {
                    "query_id": qid,
                    "type": "no_new_additions",
                    "explanation": "Seed nodes were either already present in top-5 Hybrid results or had no permitted unretrieved neighbors.",
                }

        cases_out.append(
            {
                "query_id": qid,
                "question": q_text,
                "filters": {"court": court, "decision_date_to": date_to, "document_type": doc_type},
                "filter_diagnostics": diag,
                "graph_off": off_scores,
                "graph_on": on_scores,
                "delta_passage_mrr@5": round(on_scores["passage_mrr@5"] - off_scores["passage_mrr@5"], 4),
                "delta_doc_mrr@5": round(on_scores["doc_mrr@5"] - off_scores["doc_mrr@5"], 4),
                "delta_doc_recall@5": round(on_scores["doc_recall@5"] - off_scores["doc_recall@5"], 4),
                "examined_paths": expansion["examined_paths"],
                "blocked_attempts": expansion["blocked_attempts"],
                "added_passages": [
                    {
                        "document_id": a["document_id"],
                        "passage_id": a["passage_id"],
                        "offset_start": a["offset_start"],
                        "offset_end": a["offset_end"],
                        "graph_path": a.get("graph_path"),
                    }
                    for a in expansion["additions"]
                ],
                "answer_graph_off": ans_off,
                "answer_graph_on": ans_on,
            }
        )

    n = len(cases_out)
    avg = {
        "graph_off": {
            "passage_recall@5": round(sum(c["graph_off"]["passage_recall@5"] for c in cases_out) / n, 4),
            "passage_mrr@5": round(sum(c["graph_off"]["passage_mrr@5"] for c in cases_out) / n, 4),
            "doc_recall@5": round(sum(c["graph_off"]["doc_recall@5"] for c in cases_out) / n, 4),
            "doc_mrr@5": round(sum(c["graph_off"]["doc_mrr@5"] for c in cases_out) / n, 4),
        },
        "graph_on": {
            "passage_recall@5": round(sum(c["graph_on"]["passage_recall@5"] for c in cases_out) / n, 4),
            "passage_mrr@5": round(sum(c["graph_on"]["passage_mrr@5"] for c in cases_out) / n, 4),
            "doc_recall@5": round(sum(c["graph_on"]["doc_recall@5"] for c in cases_out) / n, 4),
            "doc_mrr@5": round(sum(c["graph_on"]["doc_mrr@5"] for c in cases_out) / n, 4),
        },
    }

    out = {
        "graph_test_query_ids": list(GRAPH_TEST_QIDS),
        "selected_document_ids": GRAPH_RAG.raw.get("selected_document_ids", []),
        "selected_document_count": GRAPH_RAG.raw.get("selected_document_count", 0),
        "node_count": GRAPH_RAG.raw.get("node_count", 0),
        "edge_count": GRAPH_RAG.raw.get("edge_count", 0),
        "averages_3_cases": avg,
        "cases": cases_out,
        "unsuccessful_attempt": unsuccessful_attempt,
        "missing_metadata_docs": GRAPH_RAG.raw.get("missing_metadata_docs", []),
        "ambiguous_mentions_sample": GRAPH_RAG.raw.get("ambiguous_mentions_sample", [])[:6],
        "base_method_held_fixed": "hybrid",
    }

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVAL_DIR / "task2_graph.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}")
    print(f"  OFF avg: {avg['graph_off']}")
    print(f"  ON  avg: {avg['graph_on']}")


if __name__ == "__main__":
    main()
