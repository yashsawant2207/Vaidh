"""Task 4 Part 2: Initial vs Fine-tuned 12-class contextual legal meeting role classifier
(Steps P4.3, P4.4, P4.5).

Design guarantees:
- Architecture: microsoft/deberta-v3-small (12-class classification head, fixed seed 42).
- Initial baseline: SAME architecture, label map (0..11), spans, and context rules,
  evaluated BEFORE any gradient updates (untrained 12-label head).
- Training: 80 train meetings (3,893 spans) ONLY.
- Tuning / checkpoint selection: 10 dev meetings (316 spans) ONLY, using macro-F1.
- Fair final evaluation: 10 public_eval meetings (337 spans) using pooled macro-F1
  (0 for undefined F1) + per-class P/R/F1/reference counts.
- Client A's client_a_meeting.txt is in public_eval and NEVER enters train/dev.
"""

from __future__ import annotations

import json
import random
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_cosine_schedule_with_warmup,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import EVAL_DIR, MEETING_CLF_BASE_MODEL, MODELS_DIR
from backend.pipelines.task4_meetings import load_label_schema, load_meeting_split

SEED = 42
MAX_LENGTH = 256
BATCH_SIZE = 16
EPOCHS = 5
LR = 3e-5
SAVE_DIR = MODELS_DIR / "meeting_role_clf"


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


class SpanDataset(Dataset):
    def __init__(self, rows: list[dict[str, Any]], tokenizer: Any, max_length: int = MAX_LENGTH) -> None:
        self.rows = rows
        self.tok = tokenizer
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        r = self.rows[idx]
        enc = self.tok(
            r["context_input"],
            truncation=True,
            max_length=self.max_length,
            padding="max_length",
            return_tensors="pt",
        )
        return {
            "input_ids": enc["input_ids"].squeeze(0),
            "attention_mask": enc["attention_mask"].squeeze(0),
            "labels": torch.tensor(r["label_id"], dtype=torch.long),
        }


def evaluate_model(
    model: Any,
    loader: DataLoader,
    device: str,
    label_names: list[str],
) -> tuple[dict[str, Any], list[int], list[float]]:
    model.eval()
    y_true: list[int] = []
    y_pred: list[int] = []
    confs: list[float] = []
    with torch.inference_mode():
        for batch in loader:
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].cpu().tolist()
            logits = model(input_ids=input_ids, attention_mask=attention_mask).logits.float()
            probs = torch.softmax(logits, dim=-1)
            top_p, top_i = torch.max(probs, dim=-1)
            y_true.extend(labels)
            y_pred.extend(top_i.cpu().tolist())
            confs.extend([round(float(x), 4) for x in top_p.cpu().tolist()])

    n_labels = len(label_names)
    cm_arr = np.zeros((n_labels, n_labels), dtype=int)
    for yt, yp in zip(y_true, y_pred):
        cm_arr[yt, yp] += 1

    per_class = []
    f1_list = []
    for i, name in enumerate(label_names):
        tp = int(cm_arr[i, i])
        fp = int(cm_arr[:, i].sum() - tp)
        fn = int(cm_arr[i, :].sum() - tp)
        sup = int(cm_arr[i, :].sum())
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 0.0
        f1_list.append(f1)
        per_class.append(
            {
                "label_id": i,
                "label": name,
                "precision": round(float(prec), 4),
                "recall": round(float(rec), 4),
                "f1": round(float(f1), 4),
                "support": sup,
            }
        )
    macro_f1 = float(np.mean(f1_list))
    acc = float(np.mean([a == b for a, b in zip(y_true, y_pred)]))
    cm = cm_arr.tolist()
    metrics = {
        "span_count": len(y_true),
        "macro_f1": round(macro_f1, 4),
        "accuracy": round(acc, 4),
        "per_class": per_class,
        "confusion_matrix": cm,
    }
    return metrics, y_pred, confs


def main() -> None:
    set_seed(SEED)
    t0 = time.perf_counter()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Training Task 4 meeting classifier on device={device} (seed={SEED})", flush=True)

    label_names, name_to_id, id_to_name = load_label_schema()
    train_rows = load_meeting_split("train")
    dev_rows = load_meeting_split("dev")
    eval_rows = load_meeting_split("public_eval")

    # Hard leakage assertion: client_a_meeting.txt MUST NOT appear in train or dev!
    for sp_name, rows in (("train", train_rows), ("dev", dev_rows)):
        assert not any("client_a_meeting.txt" in r["source_file"] for r in rows), (
            f"LEAKAGE DETECTED: client_a_meeting.txt found in {sp_name}!"
        )
    print(
        f"Loaded splits: train={len(train_rows)}, dev={len(dev_rows)}, public_eval={len(eval_rows)}",
        flush=True,
    )

    tok = AutoTokenizer.from_pretrained(MEETING_CLF_BASE_MODEL)
    train_ds = SpanDataset(train_rows, tok)
    dev_ds = SpanDataset(dev_rows, tok)
    eval_ds = SpanDataset(eval_rows, tok)

    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True)
    dev_loader = DataLoader(dev_ds, batch_size=32, shuffle=False)
    eval_loader = DataLoader(eval_ds, batch_size=32, shuffle=False)

    # 1. Initialize model & evaluate INITIAL baseline BEFORE any gradient updates
    set_seed(SEED)
    model = AutoModelForSequenceClassification.from_pretrained(
        MEETING_CLF_BASE_MODEL,
        num_labels=len(label_names),
        id2label=id_to_name,
        label2id=name_to_id,
    ).float()
    model.to(device)
    print("[1/3] Evaluating initial baseline (untrained 12-label head) on public_eval...", flush=True)
    initial_eval, init_preds, init_confs = evaluate_model(model, eval_loader, device, label_names)
    print(
        f"      -> INITIAL public_eval macro-F1={initial_eval['macro_f1']:.4f} acc={initial_eval['accuracy']:.4f}",
        flush=True,
    )

    # Compute mild inverse-sqrt class weights on TRAIN only to help rare roles (RISK, LEGAL_REFERENCE, etc.)
    counts = Counter(r["label_id"] for r in train_rows)
    total_tr = len(train_rows)
    weights = [
        (total_tr / (len(label_names) * max(1, counts.get(i, 1)))) ** 0.5
        for i in range(len(label_names))
    ]
    class_weights = torch.tensor(weights, dtype=torch.float32, device=device)
    criterion = torch.nn.CrossEntropyLoss(weight=class_weights)

    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    total_steps = len(train_loader) * EPOCHS
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=int(0.1 * total_steps), num_training_steps=total_steps
    )
    amp_dtype = torch.bfloat16 if (device == "cuda" and torch.cuda.is_bf16_supported()) else torch.float32
    use_amp = (device == "cuda" and amp_dtype == torch.bfloat16)

    best_dev_f1 = -1.0
    best_epoch = 0
    history: list[dict[str, Any]] = []
    SAVE_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[2/3] Fine-tuning on 80 train meetings (amp_dtype={amp_dtype}, selecting strictly on 10 dev meetings)...", flush=True)
    for epoch in range(1, EPOCHS + 1):
        model.train()
        running_loss = 0.0
        ep_t0 = time.perf_counter()
        for batch in train_loader:
            optimizer.zero_grad(set_to_none=True)
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)
            with torch.amp.autocast("cuda", dtype=amp_dtype, enabled=use_amp):
                logits = model(input_ids=input_ids, attention_mask=attention_mask).logits
                loss = criterion(logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running_loss += float(loss.item())

        avg_loss = running_loss / max(1, len(train_loader))
        dev_m, _, _ = evaluate_model(model, dev_loader, device, label_names)
        ep_s = round(time.perf_counter() - ep_t0, 2)
        print(
            f"      Epoch {epoch}/{EPOCHS}: loss={avg_loss:.4f} dev_macro_f1={dev_m['macro_f1']:.4f} "
            f"dev_acc={dev_m['accuracy']:.4f} ({ep_s}s)",
            flush=True,
        )
        history.append(
            {
                "epoch": epoch,
                "train_loss": round(avg_loss, 4),
                "dev_macro_f1": dev_m["macro_f1"],
                "dev_accuracy": dev_m["accuracy"],
                "elapsed_s": ep_s,
            }
        )
        if dev_m["macro_f1"] > best_dev_f1:
            best_dev_f1 = dev_m["macro_f1"]
            best_epoch = epoch
            model.save_pretrained(str(SAVE_DIR))
            tok.save_pretrained(str(SAVE_DIR))

    # 3. Reload best-dev checkpoint & evaluate fairly on public_eval
    print(f"[3/3] Evaluating best-dev checkpoint (epoch {best_epoch}) on public_eval...", flush=True)
    best_model = AutoModelForSequenceClassification.from_pretrained(str(SAVE_DIR)).to(device)
    ft_eval, ft_preds, ft_confs = evaluate_model(best_model, eval_loader, device, label_names)
    print(
        f"      -> FINE-TUNED public_eval macro-F1={ft_eval['macro_f1']:.4f} acc={ft_eval['accuracy']:.4f} "
        f"(delta macro-F1={ft_eval['macro_f1'] - initial_eval['macro_f1']:+.4f})",
        flush=True,
    )

    # Save full per-span predictions for error inspection & Handwritten Q8
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    preds_path = EVAL_DIR / "task4_meeting_predictions.jsonl"
    error_examples = []
    with preds_path.open("w", encoding="utf-8") as f:
        for row, ip, ic, fp, fc in zip(eval_rows, init_preds, init_confs, ft_preds, ft_confs):
            rec = {
                "meeting_id": row["meeting_id"],
                "source_file": row["source_file"],
                "span_id": row["span_id"],
                "turn_id": row["turn_id"],
                "speaker": row["speaker"],
                "offset_start": row["offset_start"],
                "offset_end": row["offset_end"],
                "text": row["text"],
                "gold_label": row["label_name"],
                "initial_pred": id_to_name[ip],
                "initial_conf": ic,
                "finetuned_pred": id_to_name[fp],
                "finetuned_conf": fc,
                "finetuned_correct": (fp == row["label_id"]),
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if fp != row["label_id"] and len(error_examples) < 12:
                error_examples.append(rec)

    summary = {
        "base_model": MEETING_CLF_BASE_MODEL,
        "initial_baseline_explanation": (
            "Same microsoft/deberta-v3-small encoder with freshly initialised 12-label linear "
            "classification head (seed=42), evaluated BEFORE any fine-tuning updates using the exact "
            "same label order (0..11), supplied span boundaries, and surrounding-turn context formatter."
        ),
        "context_strategy": "PREV (up to 2 prior turns, 240 chars) || SPEAKER || TARGET (exact supplied span) || NEXT (1 next turn, 160 chars)",
        "hyperparameters": {
            "seed": SEED,
            "epochs": EPOCHS,
            "batch_size": BATCH_SIZE,
            "learning_rate": LR,
            "max_length": MAX_LENGTH,
            "class_weighting": "inverse_sqrt_train_freq",
            "best_epoch_selected_on_dev": best_epoch,
            "best_dev_macro_f1": round(best_dev_f1, 4),
            "device": device,
        },
        "splits": {
            "train_spans": len(train_rows),
            "dev_spans": len(dev_rows),
            "public_eval_spans": len(eval_rows),
            "client_a_meeting_excluded_from_train_dev": True,
        },
        "label_order": label_names,
        "initial_public_eval": initial_eval,
        "finetuned_public_eval": ft_eval,
        "macro_f1_delta": round(ft_eval["macro_f1"] - initial_eval["macro_f1"], 4),
        "training_history": history,
        "error_examples_sample": error_examples[:6],
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "limitations": [
            "Synthetic transcripts use recurring phrasing/templates, so high in-distribution F1 may overstate generalization to messy real-world legal meetings.",
            "Boundary ambiguities persist between RECOMMENDATION vs ACTION_ITEM and LEGAL_REFERENCE vs LEGAL_INTERPRETATION when context is subtle.",
        ],
    }
    out_path = EVAL_DIR / "task4_meetings.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path} and {preds_path}")


if __name__ == "__main__":
    main()
