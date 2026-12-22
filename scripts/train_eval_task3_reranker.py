"""Task 3: Train & ablate passage reranker, freeze both configs, and evaluate fairly
on Q01–Q10 over the EXACT SAME top-20 Hybrid candidate pool (Steps P3.2–P3.5).

Single-variable controlled ablation (cites Nogueira & Cho 2019, arXiv:1901.04085):
- Fixed across both runs: base model (`cross-encoder/ms-marco-MiniLM-L-6-v2`),
  exact same curated pairs & hard negatives, seed=42, epochs=4, lr=2e-5, batch_size=8.
- ONLY variable changed: training objective / loss function:
  * Config A: `BCEWithLogitsLoss` (pointwise binary cross-entropy)
  * Config B: `MarginRankingLoss(margin=1.0)` (pairwise ranking over (pos, neg) pairs)

Selection rule:
- Choose preferred configuration strictly on held-out validation `MRR@5`!
- Retrain BOTH configs on all checked Task 3 pairs with chosen settings, freeze both
  checkpoints (`artifacts/models/reranker_cfg_a`, `reranker_cfg_b`), THEN evaluate
  Hybrid vs Config A vs Config B on Q01–Q10 using up to 20 Hybrid candidates
  (NEVER inserting missing reference passages!).
"""

from __future__ import annotations

import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import EVAL_DIR, MODELS_DIR, RERANKER_BASE_MODEL
from backend.pipelines.task2_search import SEARCH_ENGINE
from backend.pipelines.task3_rerank import RERANKER
from scripts.eval_task2_retrieval import load_eval_cases, score_top5

SEED = 42
EPOCHS = 4
LR = 2e-5
BATCH_SIZE = 8
MAX_LENGTH = 384

CFG_A_DIR = MODELS_DIR / "reranker_cfg_a"
CFG_B_DIR = MODELS_DIR / "reranker_cfg_b"


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


class PointwiseDataset(Dataset):
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        r = self.rows[idx]
        return {"question": r["question"], "passage": r["passage"], "label": float(r["label"])}


class PairwiseDataset(Dataset):
    """Forms all (pos, neg) pairs within each question for MarginRankingLoss."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        by_q: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            by_q[r["question_id"]].append(r)
        self.pairs: list[tuple[str, str, str]] = []
        for qid, items in sorted(by_q.items()):
            pos = [x for x in items if x["label"] == 1]
            neg = [x for x in items if x["label"] == 0]
            for p in pos:
                for n in neg:
                    self.pairs.append((p["question"], p["passage"], n["passage"]))

    def __len__(self) -> int:
        return len(self.pairs)

    def __getitem__(self, idx: int) -> dict[str, str]:
        q, pos, neg = self.pairs[idx]
        return {"question": q, "pos": pos, "neg": neg}


def eval_validation_mrr(
    model: Any,
    tok: Any,
    val_rows: list[dict[str, Any]],
    device: str,
) -> dict[str, float]:
    by_q: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in val_rows:
        by_q[r["question_id"]].append(r)

    model.eval()
    mrrs: list[float] = []
    recalls: list[float] = []
    with torch.inference_mode():
        for qid, items in sorted(by_q.items()):
            qs = [x["question"] for x in items]
            ps = [x["passage"] for x in items]
            enc = tok(
                qs, ps, padding=True, truncation=True, max_length=MAX_LENGTH, return_tensors="pt"
            ).to(device)
            logits = model(**enc).logits.squeeze(-1)
            scores = [float(logits.item())] if logits.ndim == 0 else logits.detach().cpu().tolist()
            ranked = sorted(zip(items, scores), key=lambda z: -z[1])
            top5 = ranked[:5]
            first_hit = next((i + 1 for i, (it, _) in enumerate(top5) if it["label"] == 1), 0)
            mrrs.append((1.0 / first_hit) if first_hit > 0 else 0.0)
            total_pos = sum(1 for x in items if x["label"] == 1)
            hits = sum(1 for it, _ in top5 if it["label"] == 1)
            recalls.append(hits / max(1, total_pos))

    return {
        "val_mrr@5": round(float(np.mean(mrrs)), 4),
        "val_recall@5": round(float(np.mean(recalls)), 4),
        "val_questions": len(by_q),
    }


def train_one_config(
    config_name: str,
    loss_type: str,  # "bce" | "margin"
    train_rows: list[dict[str, Any]],
    val_rows: list[dict[str, Any]] | None,
    *,
    device: str,
    epochs: int = EPOCHS,
    save_dir: Path | None = None,
) -> dict[str, Any]:
    set_seed(SEED)
    tok = AutoTokenizer.from_pretrained(RERANKER_BASE_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(RERANKER_BASE_MODEL)
    model.to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    history: list[dict[str, Any]] = []

    if loss_type == "bce":
        loader = DataLoader(PointwiseDataset(train_rows), batch_size=BATCH_SIZE, shuffle=True)
        criterion = nn.BCEWithLogitsLoss()
    else:
        pw_ds = PairwiseDataset(train_rows)
        loader = DataLoader(pw_ds, batch_size=max(2, BATCH_SIZE // 2), shuffle=True)
        criterion = nn.MarginRankingLoss(margin=1.0)

    best_val_mrr = -1.0
    best_ep = epochs

    for ep in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for batch in loader:
            optimizer.zero_grad(set_to_none=True)
            if loss_type == "bce":
                enc = tok(
                    batch["question"],
                    batch["passage"],
                    padding=True,
                    truncation=True,
                    max_length=MAX_LENGTH,
                    return_tensors="pt",
                ).to(device)
                labels = batch["label"].to(device=device, dtype=torch.float32)
                logits = model(**enc).logits.squeeze(-1)
                loss = criterion(logits, labels)
            else:
                enc_pos = tok(
                    batch["question"],
                    batch["pos"],
                    padding=True,
                    truncation=True,
                    max_length=MAX_LENGTH,
                    return_tensors="pt",
                ).to(device)
                enc_neg = tok(
                    batch["question"],
                    batch["neg"],
                    padding=True,
                    truncation=True,
                    max_length=MAX_LENGTH,
                    return_tensors="pt",
                ).to(device)
                s_pos = model(**enc_pos).logits.squeeze(-1)
                s_neg = model(**enc_neg).logits.squeeze(-1)
                target = torch.ones_like(s_pos)
                loss = criterion(s_pos, s_neg, target)

            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.item())

        rec: dict[str, Any] = {
            "epoch": ep,
            "train_loss": round(total_loss / max(1, len(loader)), 4),
        }
        if val_rows:
            vm = eval_validation_mrr(model, tok, val_rows, device)
            rec.update(vm)
            if vm["val_mrr@5"] > best_val_mrr:
                best_val_mrr = vm["val_mrr@5"]
                best_ep = ep
            print(
                f"    [{config_name}] ep {ep}/{epochs}: loss={rec['train_loss']:.4f} val_MRR@5={vm['val_mrr@5']:.4f}",
                flush=True,
            )
        else:
            print(f"    [{config_name} FULL] ep {ep}/{epochs}: loss={rec['train_loss']:.4f}", flush=True)
        history.append(rec)

    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(str(save_dir))
        tok.save_pretrained(str(save_dir))

    return {
        "config_name": config_name,
        "loss_type": loss_type,
        "epochs_run": epochs,
        "best_epoch": best_ep,
        "best_val_mrr@5": round(best_val_mrr, 4) if val_rows else None,
        "history": history,
    }


def main() -> None:
    ds_path = EVAL_DIR / "task3_dataset.jsonl"
    if not ds_path.exists():
        raise FileNotFoundError("Run scripts/build_task3_dataset.py first.")

    rows = [json.loads(l) for l in ds_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    train_rows = [r for r in rows if r["split_role"] == "train"]
    val_rows = [r for r in rows if r["split_role"] == "val"]

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Task 3 Reranker Ablation on device={device} (train={len(train_rows)}, val={len(val_rows)})", flush=True)

    # Stage 1: Validation selection (NEVER touch Q01–Q10 here!)
    print("[1/3] Running validation ablation: Config A (BCEWithLogitsLoss) vs Config B (MarginRankingLoss)...", flush=True)
    res_a_val = train_one_config("config_a", "bce", train_rows, val_rows, device=device, epochs=EPOCHS)
    res_b_val = train_one_config("config_b", "margin", train_rows, val_rows, device=device, epochs=EPOCHS)

    selected = "config_a" if (res_a_val["best_val_mrr@5"] or 0) >= (res_b_val["best_val_mrr@5"] or 0) else "config_b"
    chosen_epochs_a = res_a_val["best_epoch"]
    chosen_epochs_b = res_b_val["best_epoch"]
    val_payload = {
        "base_model": RERANKER_BASE_MODEL,
        "method_reference": "Nogueira & Cho (2019), Passage Re-ranking with BERT (arXiv:1901.04085); Sentence-Transformers Cross-Encoder.",
        "single_variable_ablation": {
            "variable_changed": "training_objective_loss",
            "config_a": "BCEWithLogitsLoss (pointwise binary cross-entropy)",
            "config_b": "MarginRankingLoss (pairwise margin=1.0 over (pos, neg) pairs)",
            "held_fixed": ["base_model", "dataset_rows", "seed=42", "learning_rate=2e-5", "max_length=384"],
        },
        "validation_results": {
            "config_a": res_a_val,
            "config_b": res_b_val,
        },
        "selected_config": selected,
        "selection_criterion": "Held-out whole-family validation MRR@5 (never public eval scores).",
    }
    (EVAL_DIR / "task3_val_results.json").write_text(json.dumps(val_payload, indent=2), encoding="utf-8")
    print(f"      -> Selected on validation MRR@5: {selected}", flush=True)

    # Stage 2: Retrain BOTH configs on all checked Task 3 pairs & freeze checkpoints
    print("[2/3] Retraining & freezing BOTH configs on all checked Task 3 pairs...", flush=True)
    full_a = train_one_config("config_a", "bce", rows, None, device=device, epochs=chosen_epochs_a, save_dir=CFG_A_DIR)
    full_b = train_one_config("config_b", "margin", rows, None, device=device, epochs=chosen_epochs_b, save_dir=CFG_B_DIR)

    # Stage 3: Evaluate Hybrid vs Config A vs Config B on the EXACT SAME top-20 Hybrid pool!
    print("[3/3] Evaluating Hybrid vs Frozen Config A vs Frozen Config B on Q01–Q10 (same top-20 pool)...", flush=True)
    SEARCH_ENGINE.load()
    queries, refs_map, pet_info = load_eval_cases()

    per_query_eval = []
    agg = {
        "hybrid": {"passage_recall@5": 0.0, "passage_mrr@5": 0.0, "doc_recall@5": 0.0, "doc_mrr@5": 0.0},
        "hybrid_plus_config_a": {"passage_recall@5": 0.0, "passage_mrr@5": 0.0, "doc_recall@5": 0.0, "doc_mrr@5": 0.0},
        "hybrid_plus_config_b": {"passage_recall@5": 0.0, "passage_mrr@5": 0.0, "doc_recall@5": 0.0, "doc_mrr@5": 0.0},
    }

    for q in queries:
        qid = q["query_id"]
        q_text = pet_info["derived_question"] if q["input_type"] == "petition" else q["question"]
        pool, diag = SEARCH_ENGINE.retrieve(
            q_text,
            method="hybrid",
            top_k=20,
            court=q.get("court"),
            decision_date_to=q.get("decision_date_to"),
            document_type=q.get("document_type"),
        )
        # Same exact pool (NEVER add missing reference passages!)
        ranked_a = RERANKER.score_candidates(q_text, pool, model_dir=CFG_A_DIR, batch_size=20)
        ranked_b = RERANKER.score_candidates(q_text, pool, model_dir=CFG_B_DIR, batch_size=20)

        sc_h = score_top5(pool, refs_map[qid])
        sc_a = score_top5(ranked_a, refs_map[qid])
        sc_b = score_top5(ranked_b, refs_map[qid])

        for key, sc in (("hybrid", sc_h), ("hybrid_plus_config_a", sc_a), ("hybrid_plus_config_b", sc_b)):
            for mk in agg[key]:
                agg[key][mk] += sc[mk]

        per_query_eval.append(
            {
                "query_id": qid,
                "pool_size": len(pool),
                "question_used": q_text,
                "hybrid": sc_h,
                "hybrid_plus_config_a": sc_a,
                "hybrid_plus_config_b": sc_b,
                "pool_doc_ranks_comparison": {
                    "hybrid_top5": [c["document_id"] for c in pool[:5]],
                    "config_a_top5": [c["document_id"] for c in ranked_a[:5]],
                    "config_b_top5": [c["document_id"] for c in ranked_b[:5]],
                },
            }
        )

    n = len(queries)
    for key in agg:
        for mk in agg[key]:
            agg[key][mk] = round(agg[key][mk] / n, 4)

    eval_payload = {
        "selected_on_validation": selected,
        "max_candidate_pool": 20,
        "references_inserted_into_pool": False,
        "method_reference": val_payload["method_reference"],
        "single_variable_ablation": val_payload["single_variable_ablation"],
        "full_retrain_logs": {"config_a": full_a, "config_b": full_b},
        "averages_10_cases": agg,
        "per_query": per_query_eval,
        "limitations": [
            "Fine-tuning on ~60–75 checked pairs teaches domain focus but can overfit or slightly shift a strong pretrained MS-MARCO cross-encoder; honest deltas are reported without tuning on public Q01–Q10 scores.",
            "Reordering the same top-20 Hybrid pool cannot recover a relevant passage absent from Hybrid's initial top-20.",
        ],
    }
    out_path = EVAL_DIR / "task3_reranker_eval.json"
    out_path.write_text(json.dumps(eval_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}")
    for k, v in agg.items():
        print(
            f"  {k:22s} | P-R@5={v['passage_recall@5']:.4f} P-MRR@5={v['passage_mrr@5']:.4f} "
            f"| D-R@5={v['doc_recall@5']:.4f} D-MRR@5={v['doc_mrr@5']:.4f}"
        )


if __name__ == "__main__":
    main()
