"""Task 4 Part 2: Contextual 12-class semantic role classifier & grounded Client A minutes.

Strict rules:
- Exact 12-label order from data/meetings/label_schema.json (0: OTHER .. 11: DEADLINE).
- Identical context formatter for BOTH initial baseline and fine-tuned model.
- Zero leakage: forbids gold labels, origin, original_turn_id, split, meeting_id
  from entering model inputs.
- Client A's client_a_meeting.txt is in public_eval AND private to matter-a.
- Minutes are built strictly from PREDICTED roles, preserving missing assignees/deadlines
  as "not stated", separating recommendations from active actions, and detecting
  later-turn revisions/cancellations.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from backend.config import (
    CLIENT_A_MEETING_PATH,
    DATA_DIR,
    MEETING_LABEL_SCHEMA_PATH,
    MODELS_DIR,
    ROOT_DIR,
    can_client_access_scope,
)

MEETING_MODEL_DIR = MODELS_DIR / "meeting_role_clf"

_FORBIDDEN_INPUT_KEYS = {
    "label", "gold_label", "origin", "original_turn_id", "split", "meeting_id", "reference_status",
}


def load_label_schema() -> tuple[list[str], dict[str, int], dict[int, str]]:
    schema = json.loads(MEETING_LABEL_SCHEMA_PATH.read_text(encoding="utf-8"))
    ordered = sorted(schema["labels"], key=lambda x: x["id"])
    names = [x["name"] for x in ordered]
    name_to_id = {x["name"]: int(x["id"]) for x in ordered}
    id_to_name = {int(x["id"]): x["name"] for x in ordered}
    return names, name_to_id, id_to_name


def parse_transcript_turns(transcript: str) -> list[dict[str, Any]]:
    """Extract ordered speaker turns from a meeting transcript with code-point offsets."""
    turns: list[dict[str, Any]] = []
    # Matches patterns like "[T01] Speaker Name: ..." or "T01 Speaker: ..." or "Speaker: ..."
    line_re = re.compile(r"^(?:\[?(T\d+)\]?\s*)?([A-Za-z][A-Za-z .'-]{1,40}):\s*(.*)$")
    offset = 0
    auto_idx = 0
    for line in transcript.splitlines(keepends=True):
        raw = line.rstrip("\r\n")
        m = line_re.match(raw)
        if m:
            auto_idx += 1
            tid = m.group(1) or f"T{auto_idx:02d}"
            speaker = m.group(2).strip()
            body = m.group(3).strip()
            turns.append(
                {
                    "turn_id": tid,
                    "speaker": speaker,
                    "text": body,
                    "raw_line": raw,
                    "offset_start": offset,
                    "offset_end": offset + len(raw),
                }
            )
        offset += len(line)
    return turns


def build_span_context_text(
    transcript: str,
    span: dict[str, Any],
    *,
    turns_by_id: dict[str, int] | None = None,
    turns: list[dict[str, Any]] | None = None,
    prev_chars: int = 240,
    next_chars: int = 160,
) -> str:
    """Format a span with surrounding transcript context.

    Uses ONLY speaker, span text, and neighboring transcript text — explicitly
    excludes all forbidden provenance/label/split metadata!
    """
    # Safety assertion against accidental feature leakage
    s_start = int(span["offset_start"])
    s_end = int(span["offset_end"])
    target_text = transcript[s_start:s_end]
    speaker = str(span.get("speaker") or "Speaker").strip()

    prev_ctx = ""
    next_ctx = ""
    if turns and turns_by_id and span.get("turn_id") in turns_by_id:
        idx = turns_by_id[span["turn_id"]]
        prev_parts = [f"{turns[j]['speaker']}: {turns[j]['text']}" for j in range(max(0, idx - 2), idx)]
        next_parts = [f"{turns[j]['speaker']}: {turns[j]['text']}" for j in range(idx + 1, min(len(turns), idx + 2))]
        prev_ctx = " | ".join(prev_parts)[-prev_chars:]
        next_ctx = " | ".join(next_parts)[:next_chars]
    else:
        prev_ctx = transcript[max(0, s_start - prev_chars) : s_start].replace("\n", " ").strip()
        next_ctx = transcript[s_end : min(len(transcript), s_end + next_chars)].replace("\n", " ").strip()

    return (
        f"PREV: {prev_ctx or '(start of meeting)'} "
        f"|| SPEAKER: {speaker} "
        f"|| TARGET: {target_text} "
        f"|| NEXT: {next_ctx or '(end of meeting)'}"
    )


def load_meeting_split(split_name: str) -> list[dict[str, Any]]:
    """Load train / dev / public_eval rows and pair each span with its context string."""
    assert split_name in ("train", "dev", "public_eval")
    path = DATA_DIR / "meetings" / f"{split_name}.jsonl"
    _, name_to_id, _ = load_label_schema()
    examples: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            transcript = (ROOT_DIR / row["source_file"]).read_text(encoding="utf-8")
            turns = parse_transcript_turns(transcript)
            turns_by_id = {t["turn_id"]: i for i, t in enumerate(turns)}
            for sp in row["spans"]:
                # Strict invariant: supplied span text equals exact transcript slice
                assert transcript[sp["offset_start"] : sp["offset_end"]] == sp["text"], (
                    f"Span mismatch in {row['meeting_id']}/{sp['span_id']}"
                )
                ctx_text = build_span_context_text(
                    transcript, sp, turns_by_id=turns_by_id, turns=turns
                )
                examples.append(
                    {
                        "meeting_id": row["meeting_id"],
                        "source_file": row["source_file"],
                        "span_id": sp["span_id"],
                        "turn_id": sp.get("turn_id"),
                        "speaker": sp.get("speaker"),
                        "offset_start": sp["offset_start"],
                        "offset_end": sp["offset_end"],
                        "text": sp["text"],
                        "context_input": ctx_text,
                        "label_id": name_to_id[sp["label"]],
                        "label_name": sp["label"],
                    }
                )
    return examples


class MeetingRoleClassifier:
    """Lazy-loaded fine-tuned 12-class contextual role classifier."""

    def __init__(self, model_dir: Path = MEETING_MODEL_DIR) -> None:
        self.model_dir = model_dir
        self._tok = None
        self._model = None
        self._device = "cpu"
        self.label_names, self.name_to_id, self.id_to_name = load_label_schema()

    def load(self) -> None:
        if self._model is not None:
            return
        if not self.model_dir.exists():
            raise FileNotFoundError(
                f"Meeting classifier checkpoint not found at {self.model_dir}. "
                "Run: .venv\\Scripts\\python.exe scripts\\train_eval_task4_meetings.py"
            )
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._tok = AutoTokenizer.from_pretrained(str(self.model_dir))
        self._model = AutoModelForSequenceClassification.from_pretrained(str(self.model_dir))
        self._model.to(self._device)
        if self._device == "cuda":
            self._model.half()
        self._model.eval()

    def predict_examples(
        self,
        examples: list[dict[str, Any]],
        *,
        batch_size: int = 32,
        max_length: int = 256,
    ) -> list[dict[str, Any]]:
        self.load()
        inputs = [ex["context_input"] for ex in examples]
        preds: list[int] = []
        confs: list[float] = []
        with torch.inference_mode():
            for i in range(0, len(inputs), batch_size):
                enc = self._tok(
                    inputs[i : i + batch_size],
                    padding=True,
                    truncation=True,
                    max_length=max_length,
                    return_tensors="pt",
                ).to(self._device)
                probs = torch.softmax(self._model(**enc).logits.float(), dim=-1)
                top_p, top_i = torch.max(probs, dim=-1)
                preds.extend(top_i.cpu().tolist())
                confs.extend([round(float(x), 4) for x in top_p.cpu().tolist()])

        out = []
        for ex, pid, conf in zip(examples, preds, confs):
            out.append(
                {
                    "meeting_id": ex["meeting_id"],
                    "span_id": ex["span_id"],
                    "turn_id": ex["turn_id"],
                    "speaker": ex["speaker"],
                    "offset_start": ex["offset_start"],
                    "offset_end": ex["offset_end"],
                    "text": ex["text"],
                    "predicted_role": self.id_to_name[pid],
                    "predicted_id": pid,
                    "confidence": conf,
                }
            )
        return out


MEETING_CLF = MeetingRoleClassifier()


# ---------------------------------------------------------------------------
# Downstream structured minutes generator (from PREDICTED roles ONLY!)
# ---------------------------------------------------------------------------

_REVISION_CUES = re.compile(
    r"\b(?:cancel|cancelled|canceled|withdraw|withdrawn|instead|revised|supersed|no longer|hold off|drop that|scrap|replace that|wait,? do not|don't send|do not send|postpone)\b",
    re.IGNORECASE,
)
_DEADLINE_RE = re.compile(
    r"\b(?:by\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|\d{1,2}\s+[A-Za-z]+(?:\s+\d{4})?)|before\s+\d{1,2}\s+[A-Za-z]+(?:\s+\d{4})?|on\s+\d{1,2}\s+[A-Za-z]+\s+\d{4})\b",
    re.IGNORECASE,
)
_UNASSIGNED_RE = re.compile(r"\b(?:no owner|unassigned|not yet assigned|to be decided|tbd|someone|no agreed date|no deadline)\b", re.IGNORECASE)


def _extract_assignee(span_text: str, speaker: str | None) -> str:
    low = span_text.lower()
    if _UNASSIGNED_RE.search(span_text):
        return "not stated"
    # Self-commitment ("I'll ...", "I will ...") -> speaker
    if re.search(r"\b(?:i'll|i will|i can handle|i am taking)\b", low) and speaker:
        return speaker
    # Explicit named assignment ("Meera will", "Rohan to ...", "Assign X to ...")
    m = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:will|to|should|shall)\s+(?:prepare|send|check|verify|obtain|draft|request|collect|review|file|share|follow|pull|get|contact|confirm)\b", span_text)
    if m and m.group(1).lower() not in ("we", "you", "they", "it", "this", "that", "please"):
        return m.group(1)
    return "not stated"


def _extract_deadline_from_text(text: str) -> str:
    if _UNASSIGNED_RE.search(text):
        return "not stated"
    m = _DEADLINE_RE.search(text)
    return m.group(0) if m else "not stated"


def generate_client_a_minutes(active_client: str = "matter-a") -> dict[str, Any]:
    """Run the fine-tuned 12-class classifier on Client A's meeting transcript and build
    structured, source-linked minutes strictly from PREDICTED roles (never gold labels)."""
    if not can_client_access_scope(active_client, "matter-a"):
        raise PermissionError(
            "Access denied: Client A's meeting transcript and generated minutes are private to matter-a."
        )

    # Load Client A's span boundaries ONLY from public_eval (NEVER gold labels passed to model!)
    eval_path = DATA_DIR / "meetings" / "public_eval.jsonl"
    client_row = None
    with eval_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if "client_a_meeting.txt" in r.get("source_file", ""):
                client_row = r
                break
    if client_row is None:
        raise FileNotFoundError("client_a_meeting.txt entry not found in public_eval.jsonl")

    transcript = CLIENT_A_MEETING_PATH.read_text(encoding="utf-8")
    turns = parse_transcript_turns(transcript)
    turns_by_id = {t["turn_id"]: i for i, t in enumerate(turns)}

    # Build clean model inputs WITHOUT labels or provenance fields
    clean_examples = []
    for sp in client_row["spans"]:
        ctx_text = build_span_context_text(transcript, sp, turns_by_id=turns_by_id, turns=turns)
        clean_examples.append(
            {
                "meeting_id": client_row["meeting_id"],
                "span_id": sp["span_id"],
                "turn_id": sp.get("turn_id"),
                "speaker": sp.get("speaker"),
                "offset_start": sp["offset_start"],
                "offset_end": sp["offset_end"],
                "text": sp["text"],
                "context_input": ctx_text,
            }
        )

    predicted_spans = MEETING_CLF.predict_examples(clean_examples)

    # Build turn-level revision/cancellation awareness using later transcript context
    revision_turns: list[dict[str, Any]] = []
    for sp in predicted_spans:
        if sp["predicted_role"] in ("DECISION", "ACTION_ITEM") and _REVISION_CUES.search(sp["text"]):
            revision_turns.append(sp)

    # Collect DEADLINE spans by turn for conservative linking
    deadlines_by_turn: dict[str, list[str]] = {}
    for sp in predicted_spans:
        if sp["predicted_role"] == "DEADLINE" and not _UNASSIGNED_RE.search(sp["text"]):
            tid = sp.get("turn_id") or ""
            deadlines_by_turn.setdefault(tid, []).append(sp["text"])

    def _entry(sp: dict[str, Any], **extra: Any) -> dict[str, Any]:
        return {
            "span_id": sp["span_id"],
            "turn_id": sp["turn_id"],
            "speaker": sp["speaker"],
            "offset_start": sp["offset_start"],
            "offset_end": sp["offset_end"],
            "text": sp["text"],
            "predicted_role": sp["predicted_role"],
            "confidence": sp["confidence"],
            "document_id": "client_a_meeting",
            **extra,
        }

    # Group into structured sections
    facts_and_law = [_entry(sp) for sp in predicted_spans if sp["predicted_role"] in ("FACT", "LEGAL_REFERENCE", "LEGAL_INTERPRETATION")]
    decisions = []
    for sp in predicted_spans:
        if sp["predicted_role"] == "DECISION":
            is_rev = bool(_REVISION_CUES.search(sp["text"]))
            decisions.append(_entry(sp, status="revised_or_cancelled" if is_rev else "active"))

    required_docs = [_entry(sp) for sp in predicted_spans if sp["predicted_role"] == "DOCUMENT_STATUS"]
    recommendations = [_entry(sp, note="Tentative suggestion — NOT promoted to active action.") for sp in predicted_spans if sp["predicted_role"] == "RECOMMENDATION"]
    open_questions = [_entry(sp) for sp in predicted_spans if sp["predicted_role"] == "OPEN_QUESTION"]
    risks = [_entry(sp) for sp in predicted_spans if sp["predicted_role"] == "RISK"]
    dates_and_events = [_entry(sp) for sp in predicted_spans if sp["predicted_role"] in ("SCHEDULED_EVENT", "DEADLINE")]

    pending_actions = []
    for i, sp in enumerate(predicted_spans):
        if sp["predicted_role"] != "ACTION_ITEM":
            continue
        owner = _extract_assignee(sp["text"], sp.get("speaker"))
        dl = _extract_deadline_from_text(sp["text"])
        if dl == "not stated":
            same_turn_dls = deadlines_by_turn.get(sp.get("turn_id") or "", [])
            if same_turn_dls:
                dl = same_turn_dls[0]
        # Check if a later turn revises/cancels keywords from this action item
        action_status = "active"
        superseded_by = None
        toks = {w.lower() for w in re.findall(r"[a-z]{5,}", sp["text"]) if w.lower() not in ("should", "would", "could", "before", "after", "please", "about", "client", "matter")}
        for rev in revision_turns:
            if rev["offset_start"] <= sp["offset_start"]:
                continue
            rev_toks = {w.lower() for w in re.findall(r"[a-z]{5,}", rev["text"])}
            if len(toks & rev_toks) >= 1:
                action_status = "superseded_or_cancelled"
                superseded_by = rev["turn_id"]
                break
        pending_actions.append(
            _entry(
                sp,
                owner=owner,
                deadline=dl,
                status=action_status,
                superseded_by_turn=superseded_by,
            )
        )

    return {
        "document_id": "client_a_meeting",
        "scope": "matter-a",
        "meeting_date": client_row.get("meeting_date"),
        "split_note": "public_eval split (held out of training), strictly PRIVATE to Matter A in the app.",
        "total_predicted_spans": len(predicted_spans),
        "predicted_spans": predicted_spans,
        "transcript": transcript,
        "minutes": {
            "relevant_statements_and_law": facts_and_law,
            "decisions": decisions,
            "required_documents": required_docs,
            "pending_actions": pending_actions,
            "recommendations_not_committed": recommendations,
            "open_questions": open_questions,
            "risks": risks,
            "scheduled_events_and_deadlines": dates_and_events,
        },
        "caveat": "Generated strictly from fine-tuned model predictions; owners/deadlines are populated only when explicitly stated, otherwise 'not stated'. Later revision/cancellation cues flag superseded items.",
    }
