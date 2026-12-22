"""Pre-download and cache all 4 local pretrained models (Step P0.5).

Logs download/load wall-clock time and cache location into
artifacts/eval/model_downloads.json so the README can cite exact prep times.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "artifacts" / "eval" / "model_downloads.json"

MODELS = [
    ("dense_embeddings", "BAAI/bge-base-en-v1.5", ["*.h5", "*.ot", "*.msgpack", "tf_*", "flax_*", "rust_*", "onnx/*", "pytorch_model.bin"]),
    ("reranker_base", "cross-encoder/ms-marco-MiniLM-L-6-v2", ["*.h5", "*.ot", "*.msgpack", "tf_*", "flax_*", "rust_*", "onnx/*", "pytorch_model.bin"]),
    ("nli_claim_verifier", "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli", ["*.h5", "*.ot", "*.msgpack", "tf_*", "flax_*", "rust_*", "onnx/*", "pytorch_model.bin"]),
    ("meeting_role_base", "microsoft/deberta-v3-small", ["*.h5", "*.ot", "*.msgpack", "tf_*", "flax_*", "rust_*", "onnx/*", "pytorch_model.generator.bin"]),
]


def dir_size_mb(path: Path) -> float:
    total = sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
    return round(total / (1024 * 1024), 2)


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    results = []
    t_all = time.perf_counter()
    for role, model_id, ignores in MODELS:
        print(f"Downloading {role}: {model_id} ...", flush=True)
        t0 = time.perf_counter()
        local_dir = snapshot_download(
            repo_id=model_id,
            ignore_patterns=ignores,
        )
        dt = round(time.perf_counter() - t0, 2)
        size_mb = dir_size_mb(Path(local_dir))
        print(f"  done in {dt}s ({size_mb} MiB) -> {local_dir}", flush=True)
        results.append(
            {
                "role": role,
                "model_id": model_id,
                "elapsed_s": dt,
                "size_mib": size_mb,
                "cache_path": local_dir,
            }
        )

    payload = {
        "total_elapsed_s": round(time.perf_counter() - t_all, 2),
        "total_size_mib": round(sum(r["size_mib"] for r in results), 2),
        "models": results,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {OUT_PATH} ({payload['total_size_mib']} MiB in {payload['total_elapsed_s']}s)")


if __name__ == "__main__":
    main()
