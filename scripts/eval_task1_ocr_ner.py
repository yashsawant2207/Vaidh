"""Task 1 evaluation: OCR Character Error Rate (CER) & checked NER P/R/F1 (Step P1.5).

Saves artifacts/eval/task1_metrics.json.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import EVAL_DIR, OCR_GT_PATH, ROOT_DIR
from backend.pipelines.task1_ingest import (
    extract_and_annotate_target,
    extract_entities,
    extract_pdf_page,
    get_duplicate_registry,
)


def levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


# Devanagari digits (०-९) -> ASCII digits (0-9) for transparent secondary comparison only
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def compute_cer(reference: str, hypothesis: str) -> dict[str, Any]:
    raw_dist = levenshtein_distance(reference, hypothesis)
    raw_cer = raw_dist / max(1, len(reference))
    ref_n = norm_ws(reference)
    hyp_n = norm_ws(hypothesis)
    norm_dist = levenshtein_distance(ref_n, hyp_n)
    norm_cer = norm_dist / max(1, len(ref_n))
    # Secondary diagnostic: transliterate Devanagari numerals -> ASCII digits (raw output stays untouched!)
    hyp_num = hyp_n.translate(_DEVANAGARI_DIGITS)
    num_dist = levenshtein_distance(ref_n, hyp_num)
    num_cer = num_dist / max(1, len(ref_n))
    return {
        "ref_chars_raw": len(reference),
        "edit_dist_raw": raw_dist,
        "cer_raw": round(raw_cer, 4),
        "cer_raw_pct": round(raw_cer * 100, 2),
        "ref_chars_norm": len(ref_n),
        "edit_dist_norm": norm_dist,
        "cer_norm": round(norm_cer, 4),
        "cer_norm_pct": round(norm_cer * 100, 2),
        "edit_dist_num_norm": num_dist,
        "cer_num_norm": round(num_cer, 4),
        "cer_num_norm_pct": round(num_cer * 100, 2),
        "normalisation_rule": "NFC Unicode normalization + collapse consecutive whitespace to single space + strip (raw OCR untouched; secondary diagnostic maps Devanagari digits ०-९ to 0-9)",
    }


def eval_ocr() -> list[dict[str, Any]]:
    rows = []
    with OCR_GT_PATH.open("r", encoding="utf-8") as f:
        gt_items = [json.loads(line) for line in f if line.strip()]

    critical_tokens_map = {
        "controlled-ocr-en": ["OCR-2026-004", "INR 480,000", "INR 80,000", "NOT", "not"],
        "controlled-ocr-hi": ["OCR-2026-004", "4,80,000", "80,000", "नहीं"],
    }

    for item in gt_items:
        pdf_path = ROOT_DIR / item["path"]
        extracted = extract_pdf_page(pdf_path, item["page"], language=item["language"], force_ocr=True)
        cer = compute_cer(item["reference_text"], extracted["text"])
        hyp_n = norm_ws(extracted["text"])
        hyp_num = hyp_n.translate(_DEVANAGARI_DIGITS)
        tokens = critical_tokens_map.get(item["document_id"], [])
        token_checks = {tok: (tok in hyp_n) for tok in tokens}
        token_checks_num_norm = {tok: (tok in hyp_num) for tok in tokens}
        rows.append(
            {
                "document_id": item["document_id"],
                "path": item["path"],
                "page": item["page"],
                "language": item["language"],
                "extraction_method": extracted["extraction_method"],
                "fallback_reason": extracted["fallback_reason"],
                "reference_text": item["reference_text"],
                "extracted_text": extracted["text"],
                **cer,
                "critical_tokens_preserved": token_checks,
                "all_critical_tokens_preserved": all(token_checks.values()),
                "critical_tokens_after_digit_norm": token_checks_num_norm,
            }
        )
    return rows


# Exhaustively verified ground-truth entity types (text, label) across the 5 client PDFs
CHECKED_NER_GOLD: list[dict[str, Any]] = [
    {
        "document_id": "matter-a-petition",
        "version_id": "v1",
        "scope": "matter-a",
        "expected": [
            ("Aster Components", "ORG"),
            ("Horizon Assemblies", "ORG"),
            ("INV-2026-017", "INVOICE_REF"),
            ("INR 480,000", "AMOUNT"),
            ("INR 80,000", "AMOUNT"),
            ("INR 400,000", "AMOUNT"),
            ("12 February 2026", "DATE"),
            ("15 March 2026", "DATE"),
            ("29 March 2026", "DATE"),
        ],
    },
    {
        "document_id": "matter-a-response",
        "version_id": "v1",
        "scope": "matter-a",
        "expected": [
            ("Horizon Assemblies", "ORG"),
            ("Aster Components", "ORG"),
            ("INV-2026-017", "INVOICE_REF"),
            ("INR 480,000", "AMOUNT"),
            ("28 March 2026", "DATE"),
            ("29 March 2026", "DATE"),
        ],
    },
    {
        "document_id": "matter-a-response",
        "version_id": "v2",
        "scope": "matter-a",
        "expected": [
            ("Horizon Assemblies", "ORG"),
            ("Aster Components", "ORG"),
            ("INV-2026-017", "INVOICE_REF"),
            ("INR 480,000", "AMOUNT"),
            ("28 March 2026", "DATE"),
            ("29 March 2026", "DATE"),
            ("30 March 2026", "DATE"),
        ],
    },
    {
        "document_id": "matter-b-note",
        "version_id": "v1",
        "scope": "matter-b",
        "expected": [
            ("Malabar Trading", "ORG"),
            ("Coastal Devices", "ORG"),
            ("INV-2026-017", "INVOICE_REF"),
            ("INR 480,000", "AMOUNT"),
            ("INR 160,000", "AMOUNT"),
            ("INR 320,000", "AMOUNT"),
            ("INR 210,000", "AMOUNT"),
            ("7 April 2026", "DATE"),
        ],
    },
    {
        "document_id": "matter-b-response",
        "version_id": "v1",
        "scope": "matter-b",
        "expected": [
            ("Coastal Devices", "ORG"),
            ("Malabar Trading", "ORG"),
            ("INV-2026-017", "INVOICE_REF"),
            ("INR 480,000", "AMOUNT"),
            ("INR 160,000", "AMOUNT"),
            ("7 April 2026", "DATE"),
        ],
    },
]


def eval_ner() -> dict[str, Any]:
    tp = fp = fn = 0
    per_doc = []
    for spec in CHECKED_NER_GOLD:
        res = extract_and_annotate_target(
            spec["document_id"],
            spec["version_id"],
            active_client=spec["scope"],
            active_reply_version="v1",
            include_image=False,
        )
        pred_set = {(norm_ws(e["text"]), e["label"]) for e in res["entities"]}
        gold_set = {(norm_ws(t), l) for t, l in spec["expected"]}
        # Match subset check for core expected entities (plus report extra entities transparently)
        doc_tp = len(pred_set & gold_set)
        doc_fp = len(pred_set - gold_set)
        doc_fn = len(gold_set - pred_set)
        tp += doc_tp
        fp += doc_fp
        fn += doc_fn
        per_doc.append(
            {
                "document_id": spec["document_id"],
                "version_id": spec["version_id"],
                "tp": doc_tp,
                "fp": doc_fp,
                "fn": doc_fn,
                "gold_expected": [list(x) for x in sorted(gold_set)],
                "predicted": [list(x) for x in sorted(pred_set)],
            }
        )

    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "sample_docs": len(CHECKED_NER_GOLD),
        "gold_entity_count": tp + fn,
        "predicted_entity_count": tp + fp,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "note": "Checked expected-entity list covers core payment/party/date/invoice anchors; extra legitimate entities extracted by regex (e.g., total invoice INR 480,000 or invoice dates) appear in `fp` under strict checked-subset scoring.",
        "per_doc": per_doc,
    }


def main() -> None:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    ocr_results = eval_ocr()
    ner_results = eval_ner()
    duplicates = get_duplicate_registry()

    # Also summarize the 4 public sample PDF pages
    public_samples = []
    for doc_id in (
        "statute-contract-extract-source",
        "statute-contract-source-hi",
        "controlled-ocr-en",
        "controlled-ocr-hi",
    ):
        r = extract_and_annotate_target(doc_id, "v1", "matter-a", "v1", include_image=False)
        public_samples.append(
            {
                "document_id": r["document_id"],
                "path": r["path"],
                "page": r["page"],
                "language": r["language"],
                "extraction_method": r["extraction_method"],
                "fallback_triggered": r["fallback_triggered"],
                "fallback_reason": r["fallback_reason"],
                "char_count": len(r["text"]),
                "entity_count": len(r["entities"]),
                "negation_tokens_present": r["negation_tokens_present"],
                "preview": r["text"][:220].replace("\n", " "),
            }
        )

    out = {
        "ocr_cer": ocr_results,
        "ner_checked_sample": ner_results,
        "public_sample_pages": public_samples,
        "duplicate_checks": duplicates,
        "limitations": [
            "EasyOCR Hindi output can occasionally misread conjunct Devanagari glyphs or danda (।) punctuation, raising CER even when amounts are readable.",
            "Rule-based NER achieves high recall on structured Indian legal tokens (INR/Rs, dates, Sections, invoice IDs) but will miss arbitrary unseen person/company names.",
        ],
    }
    out_path = EVAL_DIR / "task1_metrics.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}")
    for r in ocr_results:
        print(
            f"  OCR {r['document_id']}: CER_raw={r['cer_raw_pct']}% CER_norm={r['cer_norm_pct']}% "
            f"critical_ok={r['all_critical_tokens_preserved']}"
        )
    print(f"  NER (checked sample n={ner_results['gold_entity_count']}): P={ner_results['precision']} R={ner_results['recall']} F1={ner_results['f1']}")


if __name__ == "__main__":
    main()
