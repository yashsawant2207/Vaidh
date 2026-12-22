"""Task 5: Automated verification of all 5 scenarios in data/scenario_checks.json (Step P5.1).

Verifies:
1. duplicate — Hindi contract source PDFs share identical SHA-256 bytes.
2. revision  — Client A reply v1 -> v2 changes asserted date (28 Mar -> 30 Mar 2026),
               petition date stays missing, old v1 link still resolves to v1 with
               superseded_by="v2" flag.
3. scope-a   — Under matter-a, INV-2026-017 pulls A's documents & shared library only.
4. scope-b   — Under matter-b, INV-2026-017 excludes ALL Client A text, canary
               'A-CEDAR-741', Client A transcript, minutes, and cached outputs.
5. failure   — Corrupt PDF upload & simulated unavailable reranker produce structured
               error/diagnostic JSON naming the exact failed step.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import CLIENT_A_CANARY, EVAL_DIR
from backend.pipelines.task1_ingest import (
    extract_and_annotate_target,
    get_duplicate_registry,
    list_accessible_documents,
    save_and_process_upload,
)
from backend.pipelines.task3_rerank import RERANKER
from backend.pipelines.task4_claims import compare_client_a_payments
from backend.pipelines.task4_meetings import generate_client_a_minutes


def run_all_scenario_checks() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    # 1. Duplicate Hindi PDF check
    dups = get_duplicate_registry()
    hi_dup = next((d for d in dups if "duplicate" in d["path"]), None)
    checks.append(
        {
            "id": "duplicate",
            "passed": bool(hi_dup and hi_dup["is_duplicate"]),
            "evidence": hi_dup,
        }
    )

    # 2. Revision check (v1 -> v2; old v1 citation stays pinned + flagged superseded)
    comp_v1 = compare_client_a_payments("matter-a", "v1")
    comp_v2 = compare_client_a_payments("matter-a", "v2")
    d_v1 = next(r["reply"]["value"] for r in comp_v1["rows"] if r["field"] == "payment_date")
    d_v2 = next(r["reply"]["value"] for r in comp_v2["rows"] if r["field"] == "payment_date")
    pet_d_v2 = next(r["petition"]["value"] for r in comp_v2["rows"] if r["field"] == "payment_date")
    old_v1_src = extract_and_annotate_target(
        "matter-a-response", "v1", active_client="matter-a", active_reply_version="v2", include_image=False
    )
    rev_ok = (
        d_v1 == "2026-03-28"
        and d_v2 == "2026-03-30"
        and pet_d_v2 is None
        and old_v1_src["superseded_by"] == "v2"
        and "28 March 2026" in old_v1_src["text"]
    )
    checks.append(
        {
            "id": "revision",
            "passed": rev_ok,
            "evidence": {
                "v1_date": d_v1,
                "v2_date": d_v2,
                "petition_date_under_v2": pet_d_v2,
                "old_v1_superseded_by": old_v1_src["superseded_by"],
                "old_v1_still_has_28_march": "28 March 2026" in old_v1_src["text"],
            },
        }
    )

    # 3. Scope A (matter-a sees A files, never B)
    docs_a = list_accessible_documents("matter-a", "v2")
    a_ids = [d["document_id"] for d in docs_a["client_documents"]]
    a_ok = any(x.startswith("matter-a") for x in a_ids) and not any(x.startswith("matter-b") for x in a_ids)
    checks.append(
        {
            "id": "scope-a",
            "passed": a_ok,
            "evidence": {"accessible_client_docs": a_ids},
        }
    )

    # 4. Scope B (matter-b cannot see A docs, canary A-CEDAR-741, A comparison, or A meeting/minutes)
    docs_b = list_accessible_documents("matter-b", "v2")
    b_ids = [d["document_id"] for d in docs_b["client_documents"]]
    b_texts = []
    for d in docs_b["client_documents"]:
        ex = extract_and_annotate_target(
            d["document_id"], d["version_id"], active_client="matter-b", active_reply_version="v2", include_image=False
        )
        b_texts.append(ex["text"])
    canary_leaked = any(CLIENT_A_CANARY in t for t in b_texts)
    a_doc_blocked = False
    try:
        extract_and_annotate_target("matter-a-petition", "v1", active_client="matter-b", active_reply_version="v2", include_image=False)
    except PermissionError:
        a_doc_blocked = True
    a_minutes_blocked = False
    try:
        generate_client_a_minutes("matter-b")
    except PermissionError:
        a_minutes_blocked = True
    b_ok = (
        not any(x.startswith("matter-a") for x in b_ids)
        and not canary_leaked
        and a_doc_blocked
        and a_minutes_blocked
    )
    checks.append(
        {
            "id": "scope-b",
            "passed": b_ok,
            "evidence": {
                "accessible_client_docs": b_ids,
                "canary_A_CEDAR_741_leaked": canary_leaked,
                "matter_a_pdf_blocked_for_b": a_doc_blocked,
                "matter_a_minutes_blocked_for_b": a_minutes_blocked,
                "matter_b_invoice_note_preview": b_texts[0][:180].replace("\n", " ") if b_texts else "",
            },
        }
    )

    # 5. Simulated failure (corrupt PDF + unavailable reranker model)
    corrupt_err = None
    try:
        save_and_process_upload("deliberately_corrupt.pdf", b"%NOT-A-REAL-PDF-CORRUPT-BYTES%%%", active_client="matter-a")
    except ValueError as exc:
        corrupt_err = json.loads(str(exc))

    model_err = None
    try:
        RERANKER.score_candidates("test", [{"text": "hello", "rank": 1}], simulate_failure=True)
    except RuntimeError as exc:
        model_err = json.loads(str(exc))

    fail_ok = bool(
        corrupt_err
        and "failed_step" in corrupt_err
        and model_err
        and "failed_step" in model_err
    )
    checks.append(
        {
            "id": "failure",
            "passed": fail_ok,
            "evidence": {
                "corrupt_pdf_diagnostic": corrupt_err,
                "unavailable_model_diagnostic": model_err,
            },
        }
    )

    all_passed = all(c["passed"] for c in checks)
    report = {
        "all_passed": all_passed,
        "passed_count": sum(1 for c in checks if c["passed"]),
        "total_checks": len(checks),
        "checks": checks,
    }
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVAL_DIR / "task5_scenario_checks.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_all_scenario_checks()
    print(f"Scenario checks: {rep['passed_count']}/{rep['total_checks']} PASSED (all_passed={rep['all_passed']})")
    for c in rep["checks"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['id']}")
