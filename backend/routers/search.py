"""FastAPI routes for Task 2 (Sparse/Dense/Hybrid + GraphRAG) and Task 3 (Reranker)."""

from __future__ import annotations

import json
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.pipelines.task2_graph import GRAPH_RAG
from backend.pipelines.task2_search import (
    SEARCH_ENGINE,
    derive_question_from_petition,
    generate_grounded_answer,
)
from backend.pipelines.task3_rerank import RERANKER, get_preferred_config
from backend.state import STATE

router = APIRouter()


VALID_SEARCH_METHODS = {"sparse", "dense", "hybrid", "hybrid_rerank"}


class SearchQueryRequest(BaseModel):
    question: str
    method: str = "hybrid"  # sparse | dense | hybrid | hybrid_rerank
    graph_enabled: bool = False
    court: str | None = None
    decision_date_from: str | None = None
    decision_date_to: str | None = None
    document_type: str | None = None
    top_k: int = Field(10, ge=1, le=50)


def _merge_graph_results(base: list[dict[str, Any]], additions: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    if not additions:
        return base[:top_k]
    merged: list[dict[str, Any]] = []
    seen_docs: set[str] = set()
    for r in base[:3]:
        merged.append(r)
        seen_docs.add(r["document_id"])
    for ga in additions:
        if ga["document_id"] not in seen_docs and len(merged) < top_k:
            merged.append(ga)
            seen_docs.add(ga["document_id"])
    seen_pids = {m["passage_id"] for m in merged}
    for r in base[3:]:
        if len(merged) >= top_k:
            break
        if r["passage_id"] not in seen_pids:
            merged.append(r)
            seen_pids.add(r["passage_id"])
    return [{**item, "rank": i} for i, item in enumerate(merged[:top_k], 1)]


def _execute_search(req: SearchQueryRequest) -> dict[str, Any]:
    st = STATE.snapshot()
    t0 = time.perf_counter()
    warnings: list[dict[str, Any]] = []
    method = req.method.lower()
    if method not in VALID_SEARCH_METHODS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid search method '{req.method}'. Choose one of: {', '.join(sorted(VALID_SEARCH_METHODS))}.",
        )

    # Check client-scoped cache
    cache_key = STATE.make_cache_key(
        "search",
        req.question.strip(),
        method,
        req.graph_enabled,
        req.court,
        req.decision_date_from,
        req.decision_date_to,
        req.document_type,
        req.top_k,
        st["simulate_model_failure"],
    )
    cached = STATE.cache_get(cache_key)
    if cached is not None:
        STATE.record_audit(
            "search_query",
            "allowed",
            f"Search served from client-scoped cache ({method}, {len(cached.get('results', []))} hits)",
            resource=req.question.strip()[:60],
        )
        return {**cached, "cache_hit": True, "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}

    base_method = "hybrid" if method == "hybrid_rerank" else method
    pool_k = 20 if method == "hybrid_rerank" else max(req.top_k, 10)

    try:
        candidates, diag = SEARCH_ENGINE.retrieve(
            req.question,
            method=base_method,
            top_k=pool_k,
            court=req.court or None,
            decision_date_from=req.decision_date_from or None,
            decision_date_to=req.decision_date_to or None,
            document_type=req.document_type or None,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    active_reranker = None
    if method == "hybrid_rerank":
        try:
            cfg_name, cfg_dir = get_preferred_config()
            candidates = RERANKER.score_candidates(
                req.question,
                candidates,
                model_dir=cfg_dir,
                simulate_failure=st["simulate_model_failure"],
            )
            active_reranker = cfg_name
        except RuntimeError as exc:
            try:
                err_obj = json.loads(str(exc))
            except Exception:
                err_obj = {"failed_step": "task3_rerank.score_candidates", "message": str(exc)}
            warnings.append(err_obj)
            # Graceful degraded fallback to Hybrid order (never invent fake scores!)
            active_reranker = "fallback_hybrid_only"
        except FileNotFoundError as exc:
            warnings.append({"failed_step": "task3_rerank.load", "message": str(exc)})
            active_reranker = "fallback_hybrid_only"

    graph_info = None
    final_results = candidates[: req.top_k]
    if req.graph_enabled:
        try:
            exp = GRAPH_RAG.expand(
                req.question,
                candidates,
                search_engine=SEARCH_ENGINE,
                court=req.court or None,
                decision_date_from=req.decision_date_from or None,
                decision_date_to=req.decision_date_to or None,
                document_type=req.document_type or None,
                max_additions=3,
            )
            final_results = _merge_graph_results(candidates, exp["additions"], req.top_k)
            graph_info = exp
        except Exception as exc:
            warnings.append({"failed_step": "task2_graph.expand", "message": str(exc)})

    answer = generate_grounded_answer(req.question, final_results)
    payload = {
        "active_client": st["active_client"],
        "question": req.question,
        "method": method,
        "active_reranker": active_reranker,
        "graph_enabled": req.graph_enabled,
        "corpus_coverage": {
            "indexed_records": SEARCH_ENGINE.index_meta.get("indexed_records", 0),
            "indexed_words": SEARCH_ENGINE.index_meta.get("indexed_words", 0),
            "passage_count": SEARCH_ENGINE.index_meta.get("passage_count", 0),
        },
        "filters": {
            "court": req.court,
            "decision_date_from": req.decision_date_from,
            "decision_date_to": req.decision_date_to,
            "document_type": req.document_type,
        },
        "filter_diagnostics": diag,
        "answer": answer,
        "results": final_results,
        "graph_info": graph_info,
        "warnings": warnings,
        "cache_hit": False,
        "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
    }
    if not warnings:
        STATE.cache_set(cache_key, payload)
    STATE.record_audit(
        "search_query",
        "warning" if warnings else "allowed",
        f"Searched corpus ({method}, {len(final_results)} hits{', fallback used' if warnings else ''})",
        resource=req.question.strip()[:60],
        detail=f"eligible={diag.get('eligible_passages', 0)}, graph={'on' if req.graph_enabled else 'off'}",
    )
    return payload


@router.post("/query")
def search_query(req: SearchQueryRequest) -> dict[str, Any]:
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question must not be empty.")
    return _execute_search(req)


@router.get("/petition")
def search_from_petition(
    method: str = Query("hybrid"),
    graph_enabled: bool = Query(False),
    top_k: int = Query(10, ge=1, le=50),
) -> dict[str, Any]:
    st = STATE.snapshot()
    try:
        pet_info = derive_question_from_petition(st["active_client"])
    except PermissionError as exc:
        STATE.record_audit(
            "access_blocked",
            "blocked",
            "Blocked petition-derived search under non-owner workspace",
            resource="matter-a-petition",
            detail=str(exc),
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    res = _execute_search(
        SearchQueryRequest(
            question=pet_info["derived_question"],
            method=method,
            graph_enabled=graph_enabled,
            court="Supreme Court of India",
            top_k=top_k,
        )
    )
    return {"petition_info": pet_info, **res}


@router.get("/graph-info")
def get_graph_info() -> dict[str, Any]:
    GRAPH_RAG.load()
    return {
        "selected_document_ids": GRAPH_RAG.raw.get("selected_document_ids", []),
        "selected_document_count": GRAPH_RAG.raw.get("selected_document_count", 0),
        "node_count": GRAPH_RAG.raw.get("node_count", 0),
        "edge_count": GRAPH_RAG.raw.get("edge_count", 0),
        "missing_metadata_docs": GRAPH_RAG.raw.get("missing_metadata_docs", []),
        "ambiguous_mentions_sample": GRAPH_RAG.raw.get("ambiguous_mentions_sample", [])[:8],
    }
