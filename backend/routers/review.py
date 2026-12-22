"""FastAPI routes for Task 4: payment comparison, C01–C09 claim checks, and Client A minutes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from backend.pipelines.task4_claims import (
    compare_client_a_payments,
    evaluate_all_claim_checks,
)
from backend.pipelines.task4_meetings import generate_client_a_minutes
from backend.state import STATE

router = APIRouter()


@router.get("/compare")
def get_payment_comparison() -> dict[str, Any]:
    st = STATE.snapshot()
    cache_key = STATE.make_cache_key("payment_compare")
    cached = STATE.cache_get(cache_key)
    if cached is not None:
        return cached
    try:
        res = compare_client_a_payments(st["active_client"], st["active_reply_version"])
        STATE.cache_set(cache_key, res)
        STATE.record_audit(
            "payment_compare",
            "allowed",
            f"Compared Matter A payments against reply {st['active_reply_version']}",
            resource=f"matter-a-response@{st['active_reply_version']}",
        )
        return res
    except PermissionError as exc:
        STATE.record_audit(
            "access_blocked",
            "blocked",
            "Blocked Matter A payment comparison",
            resource="matter-a-payments",
            detail=str(exc),
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.get("/claims")
def get_claim_checks(use_nli: bool = Query(True)) -> dict[str, Any]:
    st = STATE.snapshot()
    if st["active_client"] != "matter-a":
        STATE.record_audit(
            "access_blocked",
            "blocked",
            "Blocked cross-client claim checks C01–C09",
            resource="matter-a-claims",
            detail=f"Active workspace is {st['active_client']}.",
        )
        raise HTTPException(
            status_code=403,
            detail="Claim checks C01–C09 belong to Matter A (matter-a) and are isolated from Matter B.",
        )
    cache_key = STATE.make_cache_key("claim_checks", use_nli)
    cached = STATE.cache_get(cache_key)
    if cached is not None:
        return cached
    res = evaluate_all_claim_checks(use_nli_fallback=use_nli)
    STATE.cache_set(cache_key, res)
    dc = res.get("decision_counts", {})
    STATE.record_audit(
        "claim_checks",
        "allowed",
        f"Verified C01–C09 claims ({res.get('correct', 0)}/{res.get('total_claims', 0)} match, {dc.get('supported', 0)} supported)",
        resource="matter-a-claims",
    )
    return res


@router.get("/minutes")
def get_meeting_minutes() -> dict[str, Any]:
    st = STATE.snapshot()
    if st["active_client"] != "matter-a":
        STATE.record_audit(
            "access_blocked",
            "blocked",
            "Blocked cross-client access to Client A meeting minutes",
            resource="client_a_meeting.txt",
            detail=f"Active workspace is {st['active_client']}.",
        )
        raise HTTPException(
            status_code=403,
            detail="Access denied: Client A's meeting transcript and generated minutes are strictly private to matter-a.",
        )
    cache_key = STATE.make_cache_key("client_a_minutes")
    cached = STATE.cache_get(cache_key)
    if cached is not None:
        return cached
    try:
        res = generate_client_a_minutes(st["active_client"])
        STATE.cache_set(cache_key, res)
        STATE.record_audit(
            "meeting_minutes",
            "allowed",
            f"Generated Client A meeting minutes ({res.get('total_predicted_spans', 0)} spans)",
            resource="client_a_meeting.txt",
        )
        return res
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
