# Vaidh — Technical Report (Applied AI Developer Assignment, IIT Kanpur)

**Stack:** Python 3.12 (FastAPI) · React + Vite + TypeScript + Tailwind CSS (compiled SPA served from single `uvicorn` command) · **Hardware:** NVIDIA GeForce RTX 3050 6GB Laptop GPU, CUDA 12.6, 100% local execution (zero paid APIs/auth).

## 1. Architecture, Data Hygiene & Core Principle
Every extracted entity, search result, graph edge, payment cell, claim decision, and meeting minute links back to its exact source (1-indexed PDF page, 0-based Unicode code-point corpus offset, or transcript span). `scripts/audit_data.py` verified **244 corpus records / exactly 1,000,000 words** (241 judgments, 3 statutory extracts), **10 retrieval queries / 11 references**, **100 meetings / 4,546 spans**, **0 offset errors**, and exact SHA-256 identity on the Hindi duplicate PDF (`99f550c8...`). Strict isolation separates `matter-a` and `matter-b` (documents, `client_a_meeting.txt`, minutes, and `(client_id, reply_version)` cache keys). Zero leakage guards keep `Q01–Q10` and `retrieval_reference_passages.jsonl` out of Task 3 training, and `client_a_meeting.txt` out of Task 4 training/dev. All 5 client PDFs contain `U+FB01`/`U+FB02` ligatures, handled via NFKC normalization during matching while preserving raw offsets for display. Windows App Control blocked `scikit-learn`'s `_middle_term_computer.pyd`; therefore dense encoding uses pure `transformers` CLS pooling + L2 norm (`BAAI/bge-base-en-v1.5`) and Task 4 metrics use pure NumPy.

## 2. Task 1 — Ingestion, OCR, NER, Deduplication & Chunking
Only the 4 named public PDF pages and 5 one-page client PDFs were extracted (full statute PDFs retained for source inspection). `needs_ocr_fallback()` auto-routes image-only/corrupted pages to EasyOCR (`en`/`hi`).
- **OCR CER (`ocr_ground_truth.jsonl`):** English `controlled-ocr-en` achieved **`CER_raw=1.57%`**, **`CER_norm=0.94%`** with all critical tokens (`OCR-2026-004`, `INR 480,000`, `INR 80,000`, `NOT`, `not`) preserved. Hindi `controlled-ocr-hi` achieved `CER_raw=9.42%`, `CER_norm=9.12%` (`नहीं` preserved); a secondary diagnostic mapping Devanagari numerals `०-९→0-9` (raw output kept untouched) cut CER to **`3.58%`** and restored `4,80,000`/`80,000` (remaining errors: `0→O` in `२O२६` and `|`/`l` for `।`).
- **NER & Prep:** Rule-based legal NER (`n=36` across 5 client PDFs) scored `P=1.0, R=1.0, F1=1.0` (limitation: misses unseen arbitrary names). Legacy Devanagari font quirks were observed on `statute_contract_source_hi.pdf` p.2. Corpus chunking produced **5,109 verbatim overlapping passages** (250 words, 40-word overlap) with 100% invariant-checked offsets.

## 3. Task 2 — Legal Library Search & Controlled GraphRAG
All 244 records / 1,000,000 words are indexed by BM25 (`1.18s`) and FAISS `IndexFlatIP` FP16 BGE (`5,109×768`, `42.6s` on CUDA). Hybrid uses Reciprocal Rank Fusion (`k=60`, top-120 each). Null filters keep records with missing metadata (critical for `Q09` statute extract). `Q10` derives its fixed query dynamically from `petition.pdf`. Matching rule fixed pre-scoring: doc = exact `document_id` (dedup top-5); passage = same `document_id` + `text_sha256` + overlap `≥ 0.30`.

| Method (10 cases, full 1M words) | Passage R@5 | Passage MRR@5 | Doc R@5 | Doc MRR@5 |
| :--- | :---: | :---: | :---: | :---: |
| Sparse (BM25) | 0.8500 | 0.5200 | 1.0000 | **0.8833** |
| Dense (BGE + FAISS) | **0.9000** | 0.5283 | 1.0000 | 0.8500 |
| Hybrid (RRF k=60) | 0.7500 | **0.5500** | 1.0000 | 0.8583 |

**GraphRAG (`Q01`, `Q03`, `Q09`):** One NetworkX graph of **11 public corpus docs** (3 statutes + 8 judgments), **16 nodes**, and **14 verified edges** with exact verbatim quotes & offsets. Disambiguates sections via local Act context. OFF vs ON tied (`P-R@5=0.6667`, `P-MRR@5=0.4444`, `D-R@5=1.0000`, `D-MRR@5=0.7500`). **Explained unsuccessful attempt:** On `Q01`, path `sc-26aa2adfaf277f30 → law::contract_act::s74 → statute-contract-extract` was **intentionally blocked** because the statute has `null` court/date while `Q01` enforces `Supreme Court of India` & `≤ 2005-12-31`.

## 4. Task 3 — Trained Passage Reranker & Single-Variable Ablation
Mined **63 checked pairs** across **14 distinct questions and 14 distinct `train` case families** (`train=43 / 10 qs`, `val=20 / 4 held-out whole families`), verified zero-leakage via doc ID, SHA-256, and 55-char sliding n-grams (zero thematic overlap with `Q01`/`Q07`). Base model: `cross-encoder/ms-marco-MiniLM-L-6-v2` (Nogueira & Cho 2019, arXiv:1901.04085). **Single variable changed:** loss function (`Config A: BCEWithLogitsLoss` vs `Config B: MarginRankingLoss(margin=1.0)`), fixed `seed=42, lr=2e-5, max_length=384`. Both tied on held-out val (`val_MRR@5=0.8125`); `config_a` selected strictly on validation tie-breaker (`epoch 1`). Both were retrained on all 63 pairs, frozen, and evaluated on the **exact same top-20 Hybrid pool** (zero reference injection):

| Pipeline (`Q01–Q10`, top-20 pool) | Passage R@5 | Passage MRR@5 | Doc R@5 | Doc MRR@5 |
| :--- | :---: | :---: | :---: | :---: |
| Hybrid baseline | 0.7500 | 0.5500 | 1.0000 | **0.8583** |
| Hybrid + Config A (BCE, val-selected) | **0.8500** (+0.10) | 0.4900 | 1.0000 | 0.8250 |
| Hybrid + Config B (MarginRanking) | 0.7500 | **0.5750** (+0.025) | 1.0000 | 0.8250 |

Notable shifts: on `Q02`, both rerankers lifted the exact reference passage from absent → rank #2; on `Q03`, Config B promoted it from #3 → #1. **Limitation:** 63 pairs and a flat 4-question val split limit hyperparameter discrimination.

## 5. Task 4 — Evidence Review, Claims (`C01–C09`) & Meeting Role Model
**Dynamic Payment Compare:** Matched `review_example.json` dynamically (`v1`: `2026-03-28`, `v2`: `2026-03-30`, petition receipt date stays `"missing"` — never borrows invoice/due dates).
**Two-Stage Claim Checker (`C01–C09`):** Stage 1 enforces matter isolation (`C07` redacts `matter-b` text), party-vs-court attribution, amount/date consistency (catches counterfactual `C03=supported` vs `C04=unsupported`), and missing-date negation; Stage 2 uses local `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`. Score: **Accuracy `1.0` (`9/9`)**, **FAR `0.0` (`0/6`)**, **Supported accepted `3/3`**, `needs_review=0`.
**12-Class Contextual Meeting Role Classifier:** Fine-tuned `microsoft/deberta-v3-small` (`bfloat16`, inverse-sqrt class weights, context window `PREV 2 turns || SPEAKER || TARGET || NEXT 1 turn`) on 80 train meetings (`3,893` spans); selected strictly on 10 dev meetings (`316` spans, best Epoch 3 `dev_macro_f1=0.8629`). On the identical 10 `public_eval` meetings (`337` spans):

| Model | Macro-F1 | Accuracy | Best Roles (F1) | Weakest Roles (F1) |
| :--- | :---: | :---: | :--- | :--- |
| Initial (untrained 12-label head) | 0.0066 | 0.0415 | `RISK` (0.0798) | 11 roles (0.0000) |
| Fine-tuned (Epoch 3) | **0.8386** (+0.8320) | **0.8131** | `LEGAL_REF` (1.00), `SCHED_EVENT` (1.00), `LEGAL_INTERP` (0.96), `DEADLINE` (0.96) | `DECISION` (0.60), `OTHER` (0.61), `DOCUMENT_STATUS` (0.65) |

Main confusion: `DECISION` misclassified as `OTHER` (12 spans). Structured Client A minutes use **predicted roles only**, keep tentative `RECOMMENDATION`s separate from `ACTION_ITEM`s, preserve `"not stated"` for missing owners/deadlines (`M08`, `M12`), and detect revision/cancellation cues. **Limitation:** synthetic templates limit real-world generalization.

## 6. Task 5 — Dependability, Benchmark & Scaling Analysis
All **5/5 scenarios** (`duplicate`, `revision`, `scope-a`, `scope-b`, `failure`) passed (`backend/pipelines/task5_dependability.py`): `matter-b` excludes `A-CEDAR-741` and receives `HTTP 403` on Client A minutes/claims; corrupt PDF uploads and simulated unavailable reranker emit structured JSON diagnostics naming the failed step and recover gracefully.
- **Optimization (`Hybrid + Reranker config_a`, `Q01–Q10 × 2 repeats = 20 requests`, full 1M words):** Unbatched FP32 (`bs=1`, no cache) → batched FP16 (`bs=20`, query cache ON) cut **mean latency `308.92 → 72.21 ms` (-76.6%)** and **median `185.44 → 69.97 ms` (-62.3%)**; peak RAM `1,493.91 → 1,604.16 MiB` (+110 MiB from dual cached models). Quality parity: **`True`** → **KEEP**.
- **Corpus Growth (10×–100×):** Pure-Python `BM25Okapi` linear scoring becomes slow first on CPU; at 100× (~100M words), exact `IndexFlatIP` scans and embedding build dominate. GPU accelerates offline embedding and online FP16 reranking, not Python BM25 or native PDF parsing. Next steps: `bm25s`/Lucene + FAISS IVF/HNSW.

*Disclosure:* Built individually with AI coding assistance for scaffolding, refactoring around Windows App Control DLL blocks, and drafting docs; all metrics, training runs, and logs were executed and verified locally on the supplied student pack.
