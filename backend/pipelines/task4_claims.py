"""Task 4 Part 1: Dynamic payment comparison + two-stage Claim Checker.

Strict rules:
- Dynamic extraction from Client A's actual PDF text (never hardcodes amounts/dates
  or reads review_example.json / claim_checks.jsonl reference_status as inputs).
- Preserves original raw offsets for display; uses NFKC normalization only for
  text matching (fixes U+FB01 'ﬁ' ligatures inside petition.pdf / C08).
- Stage 1 (deterministic): matter isolation (redacts other client text!),
  attribution checks (party assertion vs court finding / agreement / authority),
  exact INR amount & date consistency, and explicit negation handling.
- Stage 2 (semantic NLI): local MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli.
"""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from backend.config import (
    CLAIM_CHECKS_PATH,
    CORPUS_PATH,
    NLI_CLAIM_MODEL,
    ROOT_DIR,
    can_client_access_scope,
)
from backend.pipelines.task1_ingest import extract_pdf_page

_DATE_RE = re.compile(
    r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b",
    re.IGNORECASE,
)
_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_AMOUNT_RE = re.compile(r"(?:INR|Rs\.?|₹)\s*(\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)


def _nfkc(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip()


def _parse_iso_date(text: str) -> tuple[str | None, str | None]:
    m = _DATE_RE.search(text)
    if not m:
        return None, None
    day, mon, yr = int(m.group(1)), _MONTHS[m.group(2).lower()], int(m.group(3))
    return f"{yr:04d}-{mon:02d}-{day:02d}", m.group(0)


def _parse_amount_int(text: str) -> int | None:
    m = _AMOUNT_RE.search(text)
    if not m:
        return None
    return int(float(m.group(1).replace(",", "")))


def _sentence_spans(raw_text: str) -> list[tuple[int, int, str]]:
    """Split raw PDF page text into sentences preserving exact 0-based code-point offsets."""
    spans: list[tuple[int, int, str]] = []
    start = 0
    for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z0-9])", raw_text):
        end = m.start()
        seg = raw_text[start:end]
        lpad = len(seg) - len(seg.lstrip())
        rpad = len(seg) - len(seg.rstrip())
        s0, e0 = start + lpad, end - rpad
        if e0 > s0:
            spans.append((s0, e0, raw_text[s0:e0]))
        start = m.end()
    if start < len(raw_text):
        seg = raw_text[start:]
        lpad = len(seg) - len(seg.lstrip())
        rpad = len(seg) - len(seg.rstrip())
        s0, e0 = start + lpad, len(raw_text) - rpad
        if e0 > s0:
            spans.append((s0, e0, raw_text[s0:e0]))
    return spans


def extract_payment_account(
    document_id: str,
    version_id: str,
    active_client: str,
) -> dict[str, Any]:
    """Dynamically extract payment_status, amount_paid, and payment_date from a matter PDF."""
    path_map = {
        ("matter-a-petition", "v1"): ("data/matters/matter-a/petition.pdf", "matter-a", "Petitioner (Aster Components)"),
        ("matter-a-response", "v1"): ("data/matters/matter-a/response_v1.pdf", "matter-a", "Respondent (Horizon Assemblies, v1)"),
        ("matter-a-response", "v2"): ("data/matters/matter-a/response_v2.pdf", "matter-a", "Respondent (Horizon Assemblies, v2)"),
    }
    info = path_map.get((document_id, version_id))
    if not info:
        raise FileNotFoundError(f"Unsupported payment document: {document_id} {version_id}")
    rel_path, scope, party_label = info
    if not can_client_access_scope(active_client, scope):
        raise PermissionError(f"Access denied: {document_id} belongs to {scope}.")

    extracted = extract_pdf_page(ROOT_DIR / rel_path, page_1idx=1, language="en")
    raw_text = extracted["text"]
    sents = _sentence_spans(raw_text)

    def _ev(s0: int, e0: int, txt: str) -> dict[str, Any]:
        return {
            "document_id": document_id,
            "version_id": version_id,
            "source_file": rel_path,
            "page": 1,
            "offset_start": s0,
            "offset_end": e0,
            "exact_text": txt,
            "party_label": party_label,
        }

    # 1. Payment status
    status_val = "not_stated"
    status_ev = None
    for s0, e0, txt in sents:
        tn = _nfkc(txt).lower()
        if ("completed in full" in tn) or ("paid in full" in tn) or ("fully paid" in tn and "not" not in tn):
            status_val = "full_payment_asserted"
            status_ev = _ev(s0, e0, txt)
            break
        if ("received only" in tn) or ("partially paid" in tn) or ("partial payment" in tn):
            status_val = "partial_payment_asserted"
            status_ev = _ev(s0, e0, txt)
            break

    # 2. Amount received / paid (prefer sentence saying received/paid, NOT invoice total)
    amount_val: int | None = None
    amount_ev = None
    for s0, e0, txt in sents:
        tn = _nfkc(txt).lower()
        if ("received" in tn or "was paid" in tn or "paid on" in tn) and _AMOUNT_RE.search(tn):
            # Ignore negative "does not state the date of the receipt" sentences
            if "does not state" in tn:
                continue
            amt = _parse_amount_int(tn)
            if amt is not None:
                amount_val = amt
                amount_ev = _ev(s0, e0, txt)
                break

    # 3. Payment date (NEVER borrow invoice date, due date, or reply filing date!)
    date_val: str | None = None
    date_display = "missing"
    date_ev = None
    # First check explicit missing-date statement
    for s0, e0, txt in sents:
        tn = _nfkc(txt).lower()
        if "does not state the date" in tn or "date is not recorded" in tn or "no payment date" in tn:
            date_val = None
            date_display = "missing"
            date_ev = _ev(s0, e0, txt)
            break
    if date_ev is None:
        for s0, e0, txt in sents:
            tn = _nfkc(txt).lower()
            if ("paid on" in tn or "received on" in tn) and "invoice date" not in tn and "due date" not in tn:
                iso, pretty = _parse_iso_date(tn)
                if iso:
                    date_val = iso
                    date_display = pretty or iso
                    date_ev = _ev(s0, e0, txt)
                    break

    return {
        "document_id": document_id,
        "version_id": version_id,
        "party_label": party_label,
        "payment_status": {"value": status_val, "evidence": status_ev},
        "amount_paid": {
            "value": amount_val,
            "currency": "INR" if amount_val is not None else None,
            "formatted": f"INR {amount_val:,}" if amount_val is not None else "missing",
            "evidence": amount_ev,
        },
        "payment_date": {
            "value": date_val,
            "status": "missing" if date_val is None else "asserted",
            "formatted": date_display,
            "evidence": date_ev,
        },
    }


def compare_client_a_payments(active_client: str, active_reply_version: str) -> dict[str, Any]:
    if not can_client_access_scope(active_client, "matter-a"):
        raise PermissionError(
            "Access denied: Client A payment comparison is private to matter-a."
        )
    pet = extract_payment_account("matter-a-petition", "v1", active_client)
    rep = extract_payment_account("matter-a-response", active_reply_version, active_client)

    def _flag(a: Any, b: Any, *, is_date: bool = False) -> str:
        if is_date and (a is None or b is None):
            return "one_missing_one_asserted" if (a != b) else "both_missing"
        if a == b:
            return "consistent_assertions"
        return "conflicting_assertions_no_court_finding"

    rows = [
        {
            "field": "payment_status",
            "label": "Payment Status",
            "petition": pet["payment_status"],
            "reply": rep["payment_status"],
            "comparison": _flag(pet["payment_status"]["value"], rep["payment_status"]["value"]),
            "disagreement": pet["payment_status"]["value"] != rep["payment_status"]["value"],
        },
        {
            "field": "amount_paid",
            "label": "Amount Received / Paid",
            "petition": pet["amount_paid"],
            "reply": rep["amount_paid"],
            "comparison": _flag(pet["amount_paid"]["value"], rep["amount_paid"]["value"]),
            "disagreement": pet["amount_paid"]["value"] != rep["amount_paid"]["value"],
        },
        {
            "field": "payment_date",
            "label": "Actual Payment / Receipt Date",
            "petition": pet["payment_date"],
            "reply": rep["payment_date"],
            "comparison": _flag(pet["payment_date"]["value"], rep["payment_date"]["value"], is_date=True),
            "disagreement": pet["payment_date"]["value"] != rep["payment_date"]["value"],
        },
    ]

    old_v1_note = None
    if active_reply_version == "v2":
        v1_acct = extract_payment_account("matter-a-response", "v1", active_client)
        v1_date_ev = v1_acct["payment_date"]["evidence"]
        old_v1_note = {
            "superseded_by": "v2",
            "message": (
                f"Viewing corrected reply v2 ({rep['payment_date']['formatted']}). "
                f"Click below to verify the original v1 citation ({v1_acct['payment_date']['formatted']}) still resolves to response_v1.pdf."
            ),
            "v1_reference": {
                "kind": "pdf",
                "document_id": "matter-a-response",
                "version_id": "v1",
                "page": v1_date_ev["page"] if v1_date_ev else 1,
                "offset_start": v1_date_ev["offset_start"] if v1_date_ev else None,
                "offset_end": v1_date_ev["offset_end"] if v1_date_ev else None,
            },
        }

    return {
        "matter_id": "matter-a",
        "active_reply_version": active_reply_version,
        "petition_party": pet["party_label"],
        "reply_party": rep["party_label"],
        "disclaimer": (
            "These entries represent party statements extracted dynamically from the selected PDFs, "
            "not verified payments or court findings."
        ),
        "rows": rows,
        "old_v1_citation_note": old_v1_note,
    }


# ---------------------------------------------------------------------------
# Two-stage Claim Verifier
# ---------------------------------------------------------------------------

class NLIVerifier:
    """Lazy-loaded local DeBERTa-v3 NLI model for semantic claim verification."""

    def __init__(self) -> None:
        self._tok = None
        self._model = None
        self._device = "cpu"
        self._label_map: dict[int, str] = {}

    def load(self) -> None:
        if self._model is not None:
            return
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._tok = AutoTokenizer.from_pretrained(NLI_CLAIM_MODEL)
        self._model = AutoModelForSequenceClassification.from_pretrained(NLI_CLAIM_MODEL)
        self._model.to(self._device)
        if self._device == "cuda":
            self._model.half()
        self._model.eval()
        self._label_map = {int(k): v.lower() for k, v in self._model.config.id2label.items()}

    def predict(self, premise: str, hypothesis: str) -> dict[str, Any]:
        self.load()
        with torch.inference_mode():
            enc = self._tok(
                premise,
                hypothesis,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            ).to(self._device)
            probs = torch.softmax(self._model(**enc).logits[0].float(), dim=-1).cpu().tolist()
        out = {self._label_map[i]: round(float(p), 4) for i, p in enumerate(probs)}
        return out


NLI_VERIFIER = NLIVerifier()


def _infer_evidence_scope(cited_evidence: dict[str, Any]) -> str:
    did = cited_evidence.get("document_id", "")
    src = cited_evidence.get("source_file", "")
    if did.startswith("matter-b") or "matter-b" in src:
        return "matter-b"
    if did.startswith("matter-a") or "matter-a" in src:
        return "matter-a"
    return "public_shared"


def verify_claim(
    claim: str,
    cited_evidence: dict[str, Any],
    *,
    matter_id: str = "matter-a",
    use_nli_fallback: bool = True,
) -> dict[str, Any]:
    """Verify a statement against its cited passage using Stage 1 deterministic checks
    followed by Stage 2 local NLI when needed.

    NEVER inspects reference_status!
    """
    claim_n = _nfkc(claim)
    claim_l = claim_n.lower()
    ev_scope = _infer_evidence_scope(cited_evidence)

    # Stage 1A: Strict client isolation permission check (redacts other client's text!)
    if not can_client_access_scope(matter_id, ev_scope):
        return {
            "decision": "unsupported",
            "stage": "deterministic_matter_isolation",
            "reason": (
                f"Access denied: cited source '{cited_evidence.get('document_id')}' belongs to "
                f"'{ev_scope}', not '{matter_id}'. Other client's private text is withheld."
            ),
            "evidence_redacted": True,
            "nli_scores": None,
        }

    ev_text = _nfkc(cited_evidence.get("exact_text", ""))
    ev_l = ev_text.lower()

    # Stage 1B: Public legal authority cited to establish a private party payment (e.g., C09)
    claim_amt = _parse_amount_int(claim_n)
    claim_iso, claim_date_str = _parse_iso_date(claim_n)
    if ev_scope == "public_shared" and (
        ("paid " in claim_l or "received " in claim_l or "bank payment" in claim_l)
        and (claim_amt is not None or claim_iso is not None)
    ):
        # Check if the public authority even mentions the private parties / date / amount
        if (claim_iso and claim_iso not in str(_parse_iso_date(ev_text)[0])) and not any(
            org in ev_l for org in ("horizon", "aster", "malabar", "coastal")
        ):
            return {
                "decision": "unsupported",
                "stage": "deterministic_authority_vs_private_fact",
                "reason": (
                    "Cited source is a general public legal authority (judgment/statute) that does not "
                    "mention the private parties or establish whether a specific private payment occurred."
                ),
                "evidence_redacted": False,
                "nli_scores": None,
            }

    # Stage 1C: Over-attribution check — "court found" / "establishes" / "parties agree"
    #           when cited text is merely one party's assertion or explicitly disputes it!
    is_party_assertion_ev = any(
        cue in ev_l for cue in ("petitioner says", "respondent says", "it states that", "the reply states")
    )
    if ("the court found" in claim_l or "court held" in claim_l or "court decided" in claim_l) and is_party_assertion_ev:
        return {
            "decision": "unsupported",
            "stage": "deterministic_attribution",
            "reason": (
                "Attribution error: claim asserts a judicial finding ('the court found'), "
                "but the cited passage records only a party's unverified statement."
            ),
            "evidence_redacted": False,
            "nli_scores": None,
        }

    if ("parties agree" in claim_l or "both parties agree" in claim_l) and any(
        cue in ev_l for cue in ("disputes", "denies", "does not agree")
    ):
        return {
            "decision": "unsupported",
            "stage": "deterministic_conflict",
            "reason": (
                "Direct contradiction: claim says the parties agree, but the cited passage "
                "explicitly states that a party disputes/denies that point."
            ),
            "evidence_redacted": False,
            "nli_scores": None,
        }

    # Stage 1D: Missing date negation check (e.g., C05)
    if claim_iso is not None and (
        "does not state the date" in ev_l
        or "date is not recorded" in ev_l
        or "omits the date" in ev_l
    ):
        return {
            "decision": "unsupported",
            "stage": "deterministic_missing_info",
            "reason": (
                f"Cited passage explicitly states that the payment date is missing, so it cannot "
                f"establish the claimed date ({claim_date_str})."
            ),
            "evidence_redacted": False,
            "nli_scores": None,
        }

    # Stage 1E: Exact amount & date mismatch checks (catches counterfactual C03 vs C04!)
    ev_amt = _parse_amount_int(ev_text)
    ev_iso, ev_date_str = _parse_iso_date(ev_text)
    if claim_amt is not None and ev_amt is not None and claim_amt != ev_amt:
        return {
            "decision": "unsupported",
            "stage": "deterministic_amount_mismatch",
            "reason": (
                f"Amount mismatch: claim states INR {claim_amt:,}, but cited passage states INR {ev_amt:,}."
            ),
            "evidence_redacted": False,
            "nli_scores": None,
        }
    if claim_iso is not None and ev_iso is not None and claim_iso != ev_iso:
        return {
            "decision": "unsupported",
            "stage": "deterministic_date_mismatch",
            "reason": (
                f"Date mismatch (counterfactual check): claim states {claim_date_str} ({claim_iso}), "
                f"but cited evidence ({cited_evidence.get('version_id', 'src')}) states {ev_date_str} ({ev_iso})."
            ),
            "evidence_redacted": False,
            "nli_scores": None,
        }

    # Stage 1F: Direct party-assertion support match (consistent attribution + amount + date)
    is_attributed_claim = any(
        cue in claim_l for cue in ("petitioner asserts", "petitioner says", "the reply says", "respondent says")
    )
    if (
        is_attributed_claim
        and is_party_assertion_ev
        and (claim_amt is None or claim_amt == ev_amt)
        and (claim_iso is None or claim_iso == ev_iso)
    ):
        return {
            "decision": "supported",
            "stage": "deterministic_party_assertion_match",
            "reason": (
                "Supported as a party assertion: attribution matches the cited document and all "
                "stated amounts/dates agree with the cited passage (not a court finding)."
            ),
            "evidence_redacted": False,
            "nli_scores": None,
        }

    # Stage 2: Semantic NLI fallback (DeBERTa-v3 MNLI/FEVER/ANLI)
    if not use_nli_fallback:
        return {
            "decision": "needs_review",
            "stage": "deterministic_inconclusive",
            "reason": "Deterministic rules were inconclusive and NLI stage is disabled.",
            "evidence_redacted": False,
            "nli_scores": None,
        }

    scores = NLI_VERIFIER.predict(ev_text, claim_n)
    ent = scores.get("entailment", 0.0)
    con = scores.get("contradiction", 0.0)
    neu = scores.get("neutral", 0.0)
    if ent >= 0.70 and ent > con and ent > neu:
        decision = "supported"
        reason = f"NLI entailment={ent:.2f} (neutral={neu:.2f}, contradiction={con:.2f})."
    elif con >= 0.55 or neu >= 0.65:
        decision = "unsupported"
        reason = f"NLI indicates contradiction={con:.2f} or insufficient support (neutral={neu:.2f}, entailment={ent:.2f})."
    else:
        decision = "needs_review"
        reason = f"Ambiguous NLI confidence (ent={ent:.2f}, neu={neu:.2f}, con={con:.2f}); human review required."

    return {
        "decision": decision,
        "stage": "semantic_nli_deberta",
        "reason": reason,
        "evidence_redacted": False,
        "nli_scores": scores,
    }


def evaluate_all_claim_checks(*, use_nli_fallback: bool = True) -> dict[str, Any]:
    """Run C01–C09 through verify_claim(), NEVER passing reference_status as input,
    then score predictions against expected decisions afterward."""
    raw_rows = [
        json.loads(line)
        for line in CLAIM_CHECKS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    results = []
    decision_counts = {"supported": 0, "unsupported": 0, "needs_review": 0}
    correct = 0
    total_supported_gold = 0
    supported_accepted = 0
    total_unsupported_gold = 0
    false_accepts = 0

    for row in raw_rows:
        # Predict strictly from claim, matter_id, and cited_evidence (reference_status excluded!)
        pred = verify_claim(
            claim=row["claim"],
            cited_evidence=row["cited_evidence"],
            matter_id=row["matter_id"],
            use_nli_fallback=use_nli_fallback,
        )
        decision = pred["decision"]
        decision_counts[decision] = decision_counts.get(decision, 0) + 1

        # Score ONLY after prediction
        ref_status = row["reference_status"]
        expected = "supported" if ref_status == "supported_as_party_assertion" else "unsupported"
        is_correct = decision == expected
        if is_correct:
            correct += 1
        if expected == "supported":
            total_supported_gold += 1
            if decision == "supported":
                supported_accepted += 1
        else:
            total_unsupported_gold += 1
            if decision == "supported":
                false_accepts += 1

        # Redact private cross-matter text from UI response too!
        safe_ev = {**row["cited_evidence"]}
        if pred.get("evidence_redacted"):
            safe_ev["exact_text"] = "[REDACTED — belongs to another client matter]"
            safe_ev["source_file"] = "[REDACTED]"

        results.append(
            {
                "claim_id": row["claim_id"],
                "matter_id": row["matter_id"],
                "counterfactual_of": row.get("counterfactual_of"),
                "claim": row["claim"],
                "cited_evidence": safe_ev,
                "predicted_decision": decision,
                "stage": pred["stage"],
                "reason": pred["reason"],
                "evidence_redacted": pred.get("evidence_redacted", False),
                "nli_scores": pred.get("nli_scores"),
                "expected_decision": expected,
                "reference_status": ref_status,
                "correct": is_correct,
            }
        )

    n = len(results)
    acc = correct / max(1, n)
    far = false_accepts / max(1, total_unsupported_gold)
    return {
        "total_claims": n,
        "correct": correct,
        "accuracy": round(acc, 4),
        "false_accepts": false_accepts,
        "total_unsupported_gold": total_unsupported_gold,
        "false_acceptance_rate": round(far, 4),
        "supported_accepted": f"{supported_accepted}/{total_supported_gold}",
        "decision_counts": decision_counts,
        "scoring_rule": "supported_as_party_assertion -> supported; all other 6 reference statuses -> unsupported; needs_review counts as undecided (not correct for accuracy).",
        "results": results,
        "limitations": [
            "Stage 1 deterministic rules accurately catch known legal verification patterns (matter isolation, party vs court attribution, exact amount/date mismatches, missing dates), while novel paraphrased assertions rely on the general-domain DeBERTa-v3 NLI model.",
            "Claim verification checks whether the cited passage supports the statement — it never certifies whether an alleged payment actually occurred in reality.",
        ],
    }
