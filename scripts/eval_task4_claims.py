"""Task 4 Part 1 evaluation: verify dynamic payment comparison against review_example.json
and evaluate C01–C09 claim checks (Step P4.1, P4.2).

Reference files are used STRICTLY for scoring AFTER dynamic extraction / prediction.
Saves artifacts/eval/task4_claims.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import EVAL_DIR, REVIEW_EXAMPLE_PATH
from backend.pipelines.task4_claims import (
    compare_client_a_payments,
    evaluate_all_claim_checks,
)


def check_comparison_against_reference() -> dict:
    ref = json.loads(REVIEW_EXAMPLE_PATH.read_text(encoding="utf-8"))
    comp_v1 = compare_client_a_payments("matter-a", "v1")
    comp_v2 = compare_client_a_payments("matter-a", "v2")

    v1_rows = {r["field"]: r for r in comp_v1["rows"]}
    v2_rows = {r["field"]: r for r in comp_v2["rows"]}

    checks = []
    for fspec in ref["fields"]:
        fname = fspec["field"]
        pet_exp = fspec["petition"]["value"]
        rep_exp = fspec["response_v1"]["value"]
        pet_got = v1_rows[fname]["petition"]["value"]
        rep_got = v1_rows[fname]["reply"]["value"]
        checks.append(
            {
                "field": fname,
                "petition_expected": pet_exp,
                "petition_extracted": pet_got,
                "petition_match": pet_got == pet_exp,
                "response_v1_expected": rep_exp,
                "response_v1_extracted": rep_got,
                "response_v1_match": rep_got == rep_exp,
            }
        )

    v2_date_expected = ref["revision_check"]["changed_asserted_payment_date"]
    v2_date_got = v2_rows["payment_date"]["reply"]["value"]
    v2_pet_date_got = v2_rows["payment_date"]["petition"]["value"]

    all_ok = all(c["petition_match"] and c["response_v1_match"] for c in checks) and (
        v2_date_got == v2_date_expected and v2_pet_date_got is None
    )
    return {
        "all_dynamic_extractions_matched_reference": all_ok,
        "v1_field_checks": checks,
        "v2_revision_check": {
            "expected_reply_date": v2_date_expected,
            "extracted_reply_date": v2_date_got,
            "petition_date_still_missing": v2_pet_date_got is None,
            "match": v2_date_got == v2_date_expected and v2_pet_date_got is None,
        },
    }


def main() -> None:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    comp_check = check_comparison_against_reference()
    claims_eval = evaluate_all_claim_checks(use_nli_fallback=True)
    payload = {
        "payment_comparison_check": comp_check,
        **claims_eval,
    }
    out_path = EVAL_DIR / "task4_claims.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}")
    print(f"  Dynamic comparison matched reference: {comp_check['all_dynamic_extractions_matched_reference']}")
    print(
        f"  Claim checks: acc={claims_eval['accuracy']} ({claims_eval['correct']}/{claims_eval['total_claims']}) "
        f"FAR={claims_eval['false_acceptance_rate']} supported={claims_eval['supported_accepted']} "
        f"counts={claims_eval['decision_counts']}"
    )


if __name__ == "__main__":
    main()
