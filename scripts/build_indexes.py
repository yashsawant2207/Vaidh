"""Build verbatim corpus chunks, BM25 sparse index, FAISS dense index (BGE),
and controlled GraphRAG (Steps P1.4, P2.1, P2.5).

Covers ALL 244 public records / 1,000,000 words. Never indexes private client files.
"""

from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

import faiss
import numpy as np
import torch
import torch.nn.functional as F
from rank_bm25 import BM25Okapi
from tqdm import tqdm
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import DENSE_EMBED_MODEL, INDEXES_DIR
from backend.pipelines.task1_ingest import build_corpus_passages
from backend.pipelines.task2_graph import build_legal_graph
from backend.pipelines.task2_search import tokenize_legal


def main() -> None:
    t0 = time.perf_counter()
    print("[1/4] Chunking 244 records (1,000,000 words) verbatim...", flush=True)
    chunk_summary = build_corpus_passages(target_words=250, overlap_words=40)
    print(
        f"      -> {chunk_summary['indexed_records']} docs, "
        f"{chunk_summary['indexed_words']:,} words, "
        f"{chunk_summary['passage_count']} passages",
        flush=True,
    )

    passages_path = INDEXES_DIR / "passages.jsonl"
    passages = []
    with passages_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                passages.append(json.loads(line))

    print("[2/4] Building BM25 sparse index...", flush=True)
    t_bm = time.perf_counter()
    tokenized = [tokenize_legal(p["text"]) for p in passages]
    bm25 = BM25Okapi(tokenized)
    bm25_path = INDEXES_DIR / "bm25_index.pkl"
    with bm25_path.open("wb") as f:
        pickle.dump(bm25, f, protocol=pickle.HIGHEST_PROTOCOL)
    bm25_time = round(time.perf_counter() - t_bm, 2)
    print(f"      -> saved {bm25_path.name} in {bm25_time}s", flush=True)

    print(f"[3/4] Building FAISS dense index with {DENSE_EMBED_MODEL}...", flush=True)
    t_dense = time.perf_counter()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(DENSE_EMBED_MODEL)
    model = AutoModel.from_pretrained(DENSE_EMBED_MODEL).to(device)
    if device == "cuda":
        model.half()  # Fast FP16 CLS-pooled encoding on RTX 3050 6GB VRAM
    model.eval()
    texts = [p["text"] for p in passages]
    batch_size = 64 if device == "cuda" else 16
    embs_list = []
    with torch.inference_mode():
        for i in tqdm(range(0, len(texts), batch_size), desc="Embedding passages"):
            batch_txt = texts[i : i + batch_size]
            enc = tok(
                batch_txt,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            ).to(device)
            out = model(**enc)
            cls_emb = out.last_hidden_state[:, 0].float()
            normed = F.normalize(cls_emb, p=2, dim=-1).cpu().numpy().astype("float32")
            embs_list.append(normed)
    embeddings = np.vstack(embs_list)
    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(embeddings)
    faiss_path = INDEXES_DIR / "faiss_dense.index"
    faiss.write_index(index, str(faiss_path))
    dense_time = round(time.perf_counter() - t_dense, 2)
    print(
        f"      -> saved {faiss_path.name} ({index.ntotal} x {dim}) on {device} in {dense_time}s",
        flush=True,
    )

    print("[4/4] Building controlled knowledge graph (12–14 public corpus records)...", flush=True)
    graph_payload = build_legal_graph(passages)
    print(
        f"      -> {graph_payload['selected_document_count']} docs, "
        f"{graph_payload['node_count']} nodes, "
        f"{graph_payload['edge_count']} edges",
        flush=True,
    )

    meta = {
        "indexed_records": chunk_summary["indexed_records"],
        "indexed_words": chunk_summary["indexed_words"],
        "passage_count": chunk_summary["passage_count"],
        "chunk_target_words": chunk_summary["target_words"],
        "chunk_overlap_words": chunk_summary["overlap_words"],
        "embedding_model": DENSE_EMBED_MODEL,
        "embedding_dim": int(dim),
        "device_used": device,
        "bm25_build_s": bm25_time,
        "dense_build_s": dense_time,
        "total_build_s": round(time.perf_counter() - t0, 2),
        "graph_docs": graph_payload["selected_document_count"],
        "graph_nodes": graph_payload["node_count"],
        "graph_edges": graph_payload["edge_count"],
    }
    meta_path = INDEXES_DIR / "index_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"DONE. Metadata saved to {meta_path}")


if __name__ == "__main__":
    main()
