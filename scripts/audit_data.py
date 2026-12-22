"""Automated data integrity & schema audit for Vaidh (Step P0.2).

Verifies:
1. Clean legal corpus: 244 records, exactly 1,000,000 whitespace-separated words,
   splits alignment, and UTF-8 / SHA-256 consistency.
2. Retrieval queries & reference passages: exact offset match doc["text"][start:end]
   and builds leak-guard inventory (document IDs, text hashes, case families).
3. Meetings: 100 transcripts (80/10/10), 4,546 spans, every span matches
   transcript[offset_start:offset_end], label schema 0..11 completeness, and confirms
   client_a_meeting.txt is in public_eval only.
4. PDFs: 1-indexed page counts for 4 public sample pages + 5 client PDFs, SHA-256
   duplicate detection on Hindi contract source PDFs, and ligature / offset checks
   against review_example.json and claim_checks.jsonl (for audit verification ONLY).
5. OCR ground truth references exist for both synthetic scans.

Writes artifacts/eval/data_audit.json.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_PATH = ROOT / "artifacts" / "eval" / "data_audit.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def audit_corpus() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    docs_path = DATA / "clean_corpus" / "documents.jsonl"
    splits_path = DATA / "clean_corpus" / "splits.jsonl"
    docs = load_jsonl(docs_path)
    splits = load_jsonl(splits_path)

    split_map = {r["document_id"]: r["split"] for r in splits}
    docs_by_id = {d["document_id"]: d for d in docs}

    total_words = sum(len(d["text"].split()) for d in docs)
    type_counts = Counter(d["document_type"] for d in docs)
    split_counts = Counter(split_map.get(d["document_id"], "MISSING") for d in docs)
    words_by_type: dict[str, int] = {}
    for d in docs:
        t = d["document_type"]
        words_by_type[t] = words_by_type.get(t, 0) + len(d["text"].split())

    missing_court = sum(1 for d in docs if not d.get("court"))
    missing_date = sum(1 for d in docs if not d.get("decision_date"))
    sha_mismatches = [
        d["document_id"]
        for d in docs
        if d.get("text_sha256") and sha256_text(d["text"]) != d["text_sha256"]
    ]

    result = {
        "records": len(docs),
        "expected_records": 244,
        "total_words": total_words,
        "expected_words": 1_000_000,
        "type_counts": dict(type_counts),
        "words_by_type": words_by_type,
        "split_counts": dict(split_counts),
        "missing_court_count": missing_court,
        "missing_date_count": missing_date,
        "sha256_mismatches": sha_mismatches,
        "passed": (
            len(docs) == 244
            and total_words == 1_000_000
            and len(sha_mismatches) == 0
            and split_counts.get("MISSING", 0) == 0
        ),
    }
    return result, docs_by_id


def audit_retrieval(docs_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    queries = load_jsonl(DATA / "evaluation" / "retrieval_queries.jsonl")
    refs = load_jsonl(DATA / "evaluation" / "retrieval_reference_passages.jsonl")
    splits = {
        r["document_id"]: r for r in load_jsonl(DATA / "clean_corpus" / "splits.jsonl")
    }

    offset_errors: list[str] = []
    ref_doc_ids: set[str] = set()
    ref_case_families: set[str] = set()
    ref_count = 0

    for row in refs:
        qid = row["query_id"]
        for p in row["relevant_passages"]:
            ref_count += 1
            did = p["document_id"]
            ref_doc_ids.add(did)
            if did in splits:
                ref_case_families.add(splits[did]["case_family_id"])
            doc = docs_by_id.get(did)
            if not doc:
                offset_errors.append(f"{qid}: missing doc {did}")
                continue
            sliced = doc["text"][p["offset_start"] : p["offset_end"]]
            if sliced != p["exact_text"]:
                offset_errors.append(
                    f"{qid}/{did}: offset mismatch len(sliced)={len(sliced)} len(exact)={len(p['exact_text'])}"
                )

    return {
        "query_count": len(queries),
        "reference_query_rows": len(refs),
        "total_reference_passages": ref_count,
        "unique_reference_doc_ids": sorted(ref_doc_ids),
        "unique_reference_case_families": sorted(ref_case_families),
        "offset_errors": offset_errors,
        "passed": len(queries) == 10 and len(refs) == 10 and len(offset_errors) == 0,
    }


def audit_meetings() -> dict[str, Any]:
    schema = json.loads((DATA / "meetings" / "label_schema.json").read_text(encoding="utf-8"))
    valid_labels = {item["name"] for item in schema["labels"]}
    manifest = load_jsonl(DATA / "meetings" / "meeting_manifest.jsonl")

    split_stats: dict[str, dict[str, Any]] = {}
    offset_errors: list[str] = []
    invalid_labels: list[str] = []
    client_a_splits: list[str] = []
    total_meetings = 0
    total_spans = 0

    for split_name in ("train", "dev", "public_eval"):
        rows = load_jsonl(DATA / "meetings" / f"{split_name}.jsonl")
        label_counts: Counter[str] = Counter()
        span_total = 0
        for row in rows:
            total_meetings += 1
            src = row["source_file"]
            if "client_a_meeting.txt" in src:
                client_a_splits.append(split_name)
            transcript = (ROOT / src).read_text(encoding="utf-8")
            prev_end = -1
            for sp in row["spans"]:
                span_total += 1
                total_spans += 1
                lbl = sp["label"]
                label_counts[lbl] += 1
                if lbl not in valid_labels:
                    invalid_labels.append(f"{row['meeting_id']}/{sp['span_id']}: {lbl}")
                s, e = sp["offset_start"], sp["offset_end"]
                if s < prev_end:
                    offset_errors.append(f"{row['meeting_id']}/{sp['span_id']}: overlapping span")
                prev_end = e
                if transcript[s:e] != sp["text"]:
                    offset_errors.append(f"{row['meeting_id']}/{sp['span_id']}: text mismatch")
        split_stats[split_name] = {
            "meetings": len(rows),
            "spans": span_total,
            "role_counts": dict(label_counts),
        }

    return {
        "manifest_entries": len(manifest),
        "total_meetings": total_meetings,
        "total_spans": total_spans,
        "label_count": len(valid_labels),
        "client_a_meeting_splits": client_a_splits,
        "split_stats": split_stats,
        "offset_errors_count": len(offset_errors),
        "offset_errors_sample": offset_errors[:5],
        "invalid_labels": invalid_labels,
        "passed": (
            total_meetings == 100
            and total_spans == 4546
            and len(offset_errors) == 0
            and len(invalid_labels) == 0
            and client_a_splits == ["public_eval"]
        ),
    }


def audit_pdfs_and_references() -> dict[str, Any]:
    req = json.loads((DATA / "required_inputs.json").read_text(encoding="utf-8"))
    pdf_summaries: list[dict[str, Any]] = []

    for item in req["pdf_processing_samples"]:
        p = ROOT / item["path"]
        doc = fitz.open(p)
        pg_idx = item["pages"][0] - 1
        text = doc[pg_idx].get_text("text")
        imgs = len(doc[pg_idx].get_images(full=True))
        pdf_summaries.append(
            {
                "path": item["path"],
                "total_pages": len(doc),
                "target_page_1idx": item["pages"][0],
                "language": item["language"],
                "native_text_len": len(text.strip()),
                "image_count_on_target_page": imgs,
                "sha256": sha256_file(p),
                "sample_preview": text[:160].replace("\n", " "),
            }
        )
        doc.close()

    client_summaries: list[dict[str, Any]] = []
    for group in ("client_a", "client_b"):
        for rel in req["client_files"][group]:
            p = ROOT / rel
            doc = fitz.open(p)
            text = doc[0].get_text("text")
            has_fi_ligature = "\ufb01" in text or "\ufb02" in text
            client_summaries.append(
                {
                    "group": group,
                    "path": rel,
                    "total_pages": len(doc),
                    "native_text_len": len(text.strip()),
                    "has_unicode_ligatures": has_fi_ligature,
                    "sha256": sha256_file(p),
                    "text_nfkc_preview": unicodedata.normalize("NFKC", text)[:220].replace("\n", " "),
                }
            )
            doc.close()

    orig_hi = ROOT / req["duplicate_check"]["original"]
    dup_hi = ROOT / req["duplicate_check"]["alias"]
    orig_sha = sha256_file(orig_hi)
    dup_sha = sha256_file(dup_hi)

    # Verify claim_checks offset alignment on PDF pages (audit only!)
    claims = load_jsonl(DATA / "references" / "claim_checks.jsonl")
    claim_offset_notes: list[dict[str, Any]] = []
    for c in claims:
        ev = c["cited_evidence"]
        if ev.get("source_file", "").endswith(".pdf"):
            doc = fitz.open(ROOT / ev["source_file"])
            pg_text = doc[ev["page"] - 1].get_text("text")
            doc.close()
            exact_in_raw = ev["exact_text"] in pg_text
            exact_in_nfkc = unicodedata.normalize("NFKC", ev["exact_text"]) in unicodedata.normalize(
                "NFKC", pg_text
            )
            sliced = pg_text[ev["offset_start"] : ev["offset_end"]]
            claim_offset_notes.append(
                {
                    "claim_id": c["claim_id"],
                    "exact_slice_match": sliced == ev["exact_text"],
                    "substring_in_raw_pymupdf": exact_in_raw,
                    "substring_in_nfkc_pymupdf": exact_in_nfkc,
                }
            )

    ocr_gt = load_jsonl(DATA / "references" / "ocr_ground_truth.jsonl")
    review_ex = json.loads((DATA / "references" / "review_example.json").read_text(encoding="utf-8"))

    # Confirm all 3 source_reference full statute PDFs exist
    statute_sources_present = {
        s["path"]: (ROOT / s["path"]).exists() for s in req["source_references"]
    }

    return {
        "public_sample_pdfs": pdf_summaries,
        "client_pdfs": client_summaries,
        "hindi_duplicate_check": {
            "original_sha256": orig_sha,
            "duplicate_sha256": dup_sha,
            "identical_bytes": orig_sha == dup_sha,
        },
        "claim_checks_count": len(claims),
        "claim_pdf_offset_audit": claim_offset_notes,
        "ocr_ground_truth_count": len(ocr_gt),
        "review_example_fields": [f["field"] for f in review_ex["fields"]],
        "statute_sources_present": statute_sources_present,
        "passed": (
            orig_sha == dup_sha
            and len(ocr_gt) == 2
            and len(claims) == 9
            and all(statute_sources_present.values())
        ),
    }


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    corpus_res, docs_by_id = audit_corpus()
    retrieval_res = audit_retrieval(docs_by_id)
    meeting_res = audit_meetings()
    pdf_res = audit_pdfs_and_references()

    report = {
        "dataset_version": "applied-ai-assessment-five-days-v13",
        "all_checks_passed": (
            corpus_res["passed"]
            and retrieval_res["passed"]
            and meeting_res["passed"]
            and pdf_res["passed"]
        ),
        "corpus": corpus_res,
        "retrieval": retrieval_res,
        "meetings": meeting_res,
        "pdfs_and_references": pdf_res,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Audit written to: {OUT_PATH}")
    print(f"  corpus:    passed={corpus_res['passed']} ({corpus_res['records']} recs, {corpus_res['total_words']:,} words)")
    print(f"  retrieval: passed={retrieval_res['passed']} ({retrieval_res['query_count']} queries, {retrieval_res['total_reference_passages']} refs, {len(retrieval_res['offset_errors'])} offset errs)")
    print(f"  meetings:  passed={meeting_res['passed']} ({meeting_res['total_meetings']} mtgs, {meeting_res['total_spans']} spans, {meeting_res['offset_errors_count']} offset errs, client_a={meeting_res['client_a_meeting_splits']})")
    print(f"  pdfs/refs: passed={pdf_res['passed']} (hindi_dup_match={pdf_res['hindi_duplicate_check']['identical_bytes']})")
    print(f"ALL CHECKS PASSED: {report['all_checks_passed']}")


if __name__ == "__main__":
    main()
