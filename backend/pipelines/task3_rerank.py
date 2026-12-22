"""Task 3: Passage Reranker inference (loads frozen Config A / Config B checkpoints)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from backend.config import EVAL_DIR, MODELS_DIR

CFG_A_DIR = MODELS_DIR / "reranker_cfg_a"
CFG_B_DIR = MODELS_DIR / "reranker_cfg_b"


def get_preferred_config() -> tuple[str, Path]:
    val_path = EVAL_DIR / "task3_val_results.json"
    if val_path.exists():
        data = json.loads(val_path.read_text(encoding="utf-8"))
        winner = data.get("selected_config", "config_a")
        if winner == "config_b" and CFG_B_DIR.exists():
            return "config_b", CFG_B_DIR
    return "config_a", CFG_A_DIR


class RerankerService:
    """Singleton lazy-loaded cross-encoder reranker with FP16 batched GPU inference."""

    def __init__(self) -> None:
        self._models: dict[str, tuple[Any, Any, str]] = {}

    def load(self, model_dir: Path, *, use_fp16: bool = True) -> tuple[Any, Any, str]:
        key = f"{model_dir.resolve()}::fp16={use_fp16}"
        if key in self._models:
            return self._models[key]
        if not model_dir.exists():
            raise FileNotFoundError(
                f"Reranker checkpoint not found at {model_dir}. "
                "Run: .venv\\Scripts\\python.exe scripts\\train_eval_task3_reranker.py"
            )
        device = "cuda" if torch.cuda.is_available() else "cpu"
        tok = AutoTokenizer.from_pretrained(str(model_dir))
        model = AutoModelForSequenceClassification.from_pretrained(str(model_dir))
        model.to(device)
        if device == "cuda" and use_fp16:
            model.half()
        model.eval()
        self._models[key] = (tok, model, device)
        return tok, model, device

    def score_candidates(
        self,
        question: str,
        candidates: list[dict[str, Any]],
        *,
        model_dir: Path | None = None,
        batch_size: int = 16,
        use_fp16: bool = True,
        max_length: int = 384,
        simulate_failure: bool = False,
    ) -> list[dict[str, Any]]:
        """Score up to top-20 Hybrid candidates against `question` and sort highest first."""
        if simulate_failure:
            raise RuntimeError(
                json.dumps(
                    {
                        "failed_step": "task3_rerank.score_candidates",
                        "error_type": "SimulatedModelUnavailableError",
                        "message": "Preferred cross-encoder reranker model is temporarily unavailable (simulated failure).",
                        "recovery": "Falling back to un-reranked Hybrid RRF order. Toggle off 'Sim Failure' to restore reranking.",
                    }
                )
            )
        if not candidates:
            return []
        target_dir = model_dir or get_preferred_config()[1]
        tok, model, device = self.load(target_dir, use_fp16=use_fp16)

        scores: list[float] = []
        with torch.inference_mode():
            for i in range(0, len(candidates), batch_size):
                batch = candidates[i : i + batch_size]
                qs = [question] * len(batch)
                ps = [c["text"] for c in batch]
                enc = tok(
                    qs,
                    ps,
                    padding=True,
                    truncation=True,
                    max_length=max_length,
                    return_tensors="pt",
                ).to(device)
                logits = model(**enc).logits.squeeze(-1)
                if logits.ndim == 0:
                    scores.append(float(logits.item()))
                else:
                    scores.extend([float(x) for x in logits.detach().cpu().tolist()])

        enriched = []
        for orig_rank, (c, sc) in enumerate(zip(candidates, scores), 1):
            enriched.append(
                {
                    **c,
                    "hybrid_rank": c.get("rank", orig_rank),
                    "reranker_score": round(sc, 5),
                    "score": round(sc, 5),
                    "retrieval_source": f"{c.get('retrieval_source', 'hybrid_rrf')}+rerank",
                }
            )
        enriched.sort(key=lambda x: -x["reranker_score"])
        for new_rank, item in enumerate(enriched, 1):
            item["rank"] = new_rank
            item["rank_delta"] = item["hybrid_rank"] - new_rank
        return enriched


RERANKER = RerankerService()
