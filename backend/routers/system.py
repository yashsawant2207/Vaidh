"""System state, metrics, scenario checks, and reset endpoints."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.config import EVAL_DIR, GRAPH_DIR, INDEXES_DIR
from backend.state import STATE

router = APIRouter()


class StateUpdateRequest(BaseModel):
    active_client: str | None = None
    active_reply_version: str | None = None
    simulate_model_failure: bool | None = None


def _read_json_safe(path) -> Any | None:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


@router.get("/state")
def get_state() -> dict[str, Any]:
    return STATE.snapshot()


@router.post("/state")
def update_state(payload: StateUpdateRequest) -> dict[str, Any]:
    try:
        return STATE.update(
            active_client=payload.active_client,
            active_reply_version=payload.active_reply_version,
            simulate_model_failure=payload.simulate_model_failure,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/reset")
def reset_demo() -> dict[str, Any]:
    return STATE.reset_demo()


@router.get("/audit-log")
def get_audit_log(limit: int = 100) -> dict[str, Any]:
    return STATE.get_audit_log(limit=limit)


@router.get("/metrics")
def get_all_metrics() -> dict[str, Any]:
    return {
        "data_audit": _read_json_safe(EVAL_DIR / "data_audit.json"),
        "index_meta": _read_json_safe(INDEXES_DIR / "index_meta.json"),
        "graph_meta": _read_json_safe(GRAPH_DIR / "legal_graph_summary.json"),
        "task1_metrics": _read_json_safe(EVAL_DIR / "task1_metrics.json"),
        "task2_retrieval": _read_json_safe(EVAL_DIR / "task2_retrieval.json"),
        "task2_graph": _read_json_safe(EVAL_DIR / "task2_graph.json"),
        "task3_dataset_summary": _read_json_safe(EVAL_DIR / "task3_dataset_summary.json"),
        "task3_val_results": _read_json_safe(EVAL_DIR / "task3_val_results.json"),
        "task3_reranker_eval": _read_json_safe(EVAL_DIR / "task3_reranker_eval.json"),
        "task4_claims": _read_json_safe(EVAL_DIR / "task4_claims.json"),
        "task4_meetings": _read_json_safe(EVAL_DIR / "task4_meetings.json"),
        "task5_scenario_checks": _read_json_safe(EVAL_DIR / "task5_scenario_checks.json"),
        "task5_perf_benchmark": _read_json_safe(EVAL_DIR / "task5_perf_benchmark.json"),
    }
