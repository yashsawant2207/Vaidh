# Vaidh — Local Legal AI Workbench

**IIT Kanpur Exploration Lab — Applied AI Developer Assignment**  
100% local application built with **Python 3.12 (FastAPI)** and **React (Vite + TypeScript + Tailwind CSS)**. Compiled SPA is served directly by FastAPI so reviewers launch everything with **one command**.

> Original student-pack README is preserved at [docs/STUDENT_PACK_README.md](docs/STUDENT_PACK_README.md).

---

## Hardware & Environment Tested
- **OS:** Windows (64-bit)
- **GPU:** NVIDIA GeForce RTX 3050 6GB Laptop GPU (`CUDA 12.6`, `torch==2.14.1+cu126`, automatic CPU fallback if no GPU)
- **Node / npm:** `v26.13.1` / `11.20.0` (only needed to rebuild `frontend/dist`; pre-built `frontend/dist` is included)
- **Python manager:** `uv 0.12.9` with Python `3.12.14` (`.venv` excluded from submission ZIP)

---

## Exact Data Placement
Keep the supplied dataset untouched under `data/` relative to the repository root:
- `data/clean_corpus/` (`documents.jsonl`, `splits.jsonl`) — 244 records / 1,000,000 words
- `data/raw_pdfs/` — 7 public PDFs (4 named pages processed; full statutes retained for source inspection)
- `data/matters/matter-a/` & `data/matters/matter-b/` — 5 one-page private client PDFs
- `data/meetings/` — 100 transcripts (`80 train / 10 dev / 10 public_eval`), `label_schema.json`, `ANNOTATION_GUIDE.md`
- `data/evaluation/` & `data/references/` — `Q01–Q10`, reference passages, OCR GT, `review_example.json`, `C01–C09`

---

## Quick Setup & Single-Command Launch

### 1. Create environment & install dependencies
```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe torch torchvision --index-url https://download.pytorch.org/whl/cu126
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```
*(CPU-only reviewers may omit `--index-url https://download.pytorch.org/whl/cu126`.)*

### 2. Run the app (single command — serves API + compiled React UI)
```powershell
.venv\Scripts\uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Open **http://127.0.0.1:8000** in any browser. No login or API keys required.

### 3. Optional: Rebuild frontend from source
```powershell
cd frontend
npm install
npm run build
cd ..
```

---

## Reproducing Models, Indexes & All Evaluations

| Step | Command | Prep Time (RTX 3050) | Key Output |
| :--- | :--- | :---: | :--- |
| Data integrity audit | `.venv\Scripts\python.exe scripts\audit_data.py` | ~10 s | `artifacts/eval/data_audit.json` |
| Download 4 HF models (`1,253 MiB`) | `.venv\Scripts\python.exe scripts\download_models.py` | network-dep. | `artifacts/eval/model_downloads.json` |
| Task 1 OCR CER & NER | `.venv\Scripts\python.exe scripts\eval_task1_ocr_ner.py` | ~60 s | `artifacts/eval/task1_metrics.json` |
| Build BM25 + FAISS BGE + Graph | `.venv\Scripts\python.exe scripts\build_indexes.py` | ~56 s | `artifacts/indexes/*`, `artifacts/graph/*` |
| Task 2.1 Sparse/Dense/Hybrid | `.venv\Scripts\python.exe scripts\eval_task2_retrieval.py` | ~13 s | `artifacts/eval/task2_retrieval.json` |
| Task 2.2 GraphRAG OFF vs ON | `.venv\Scripts\python.exe scripts\eval_task2_graph.py` | ~13 s | `artifacts/eval/task2_graph.json` |
| Task 3 Build 63 checked pairs | `.venv\Scripts\python.exe scripts\build_task3_dataset.py` | <1 s | `artifacts/eval/task3_dataset.jsonl` |
| Task 3 Train/Ablate/Freeze/Eval | `.venv\Scripts\python.exe scripts\train_eval_task3_reranker.py` | ~3 min | `artifacts/models/reranker_cfg_{a,b}/`, `artifacts/eval/task3_reranker_eval.json` |
| Task 4.1 Compare + C01–C09 | `.venv\Scripts\python.exe scripts\eval_task4_claims.py` | ~5 s | `artifacts/eval/task4_claims.json` |
| Task 4.2 Meeting Role Classifier | `.venv\Scripts\python.exe scripts\train_eval_task4_meetings.py` | ~9 min | `artifacts/models/meeting_role_clf/`, `artifacts/eval/task4_meetings.json` |
| Task 5 Scenario Checks (5/5) | `.venv\Scripts\python.exe -m backend.pipelines.task5_dependability` | ~2 s | `artifacts/eval/task5_scenario_checks.json` |
| Task 5 Before/After Benchmark | `.venv\Scripts\python.exe scripts\benchmark_task5_perf.py` | ~18 s | `artifacts/eval/task5_perf_benchmark.json` |

### Reset Demo State
Click **Reset** in the top bar of the UI, or call:
```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/system/reset
```
This resets `active_client="matter-a"`, `active_reply_version="v1"`, `simulate_model_failure=false`, and clears the server-side cache.

---

## Key Measured Results Summary

- **Task 1 (OCR & NER):** EN scan `CER_raw=1.57%`, `CER_norm=0.94%` (all critical tokens preserved). HI scan `CER_raw=9.42%`, `CER_norm=9.12%` (`नहीं` preserved; secondary diagnostic `०-९→0-9` reduces CER to `3.58%`, raw OCR untouched). Rule-based NER (`n=36` across 5 client PDFs): `P=1.0, R=1.0, F1=1.0`. Hindi duplicate SHA-256 matched identically (`99f550c8...`).
- **Task 2.1 (Search over 244 records / 1,000,000 words):** Sparse `P-MRR@5=0.5200`, Dense `0.5283` (`P-R@5=0.9000`), Hybrid RRF `P-MRR@5=0.5500` (all `D-R@5=1.0000`).
- **Task 2.2 (GraphRAG, 11 docs, Q01/Q03/Q09):** OFF = ON (`P-MRR@5=0.4444`, `D-MRR@5=0.7500`). Filter-respecting blocked path logged on `Q01`.
- **Task 3 (Reranker, 63 pairs / 14 families, top-20 Hybrid pool):** Config A (`BCEWithLogitsLoss`, val-selected tie `0.8125`) lifted `P-R@5` **`0.7500 → 0.8500` (+0.10)**; Config B (`MarginRankingLoss`) lifted `P-MRR@5` **`0.5500 → 0.5750` (+0.025)**.
- **Task 4.1 (Dynamic Compare + C01–C09):** `review_example.json` matched dynamically (`v1` 28 Mar, `v2` 30 Mar, petition date `missing`). Claim checks: **Accuracy `1.0 (9/9)`**, **FAR `0.0 (0/6)`**, supported `3/3`, `C07` redacted.
- **Task 4.2 (12-class Meeting Role Classifier, 337 `public_eval` spans):** Initial **`macro-F1=0.0066`** → Fine-tuned (Epoch 3, selected on dev `0.8629`) **`macro-F1=0.8386` (+0.8320)**, `acc=0.8131`.
- **Task 5 (Dependability & Perf):** **5/5 scenarios passed** (`duplicate`, `revision`, `scope-a`, `scope-b`, `failure`). `Hybrid + Reranker` mean latency **`308.92 → 72.21 ms` (-76.6%)**, median `185.44 → 69.97 ms`, peak RAM `1,493.91 → 1,604.16 MiB`, quality parity **`True`** (`KEEP`).

---

## Assumptions, Limitations & Workarounds
1. **Windows App Control DLL block:** `_middle_term_computer.pyd` in `scikit-learn` was blocked by OS policy, so BGE encoding uses pure `transformers` CLS pooling + L2 normalization and Task 4 evaluation uses pure NumPy metrics.
2. **Unicode ligatures & Devanagari fonts:** All 5 client PDFs contain `U+FB01`/`U+FB02` ligatures; NFKC normalization is applied during comparison/matching while keeping raw display offsets. `statute_contract_source_hi.pdf` p.2 shows legacy Devanagari font quirks under native extraction.
3. **Small Task 3 dataset & synthetic meetings:** 63 curated Task 3 pairs and a 4-question held-out val split produce a tie on val `MRR@5`; meeting transcripts use recurring synthetic templates that limit real-world generalization.
4. **Rule-based NER scope:** High precision/recall on structured Indian legal tokens (INR/Rs, dates, Sections, invoice IDs), but misses arbitrary unseen person/organization names.
5. **Model Weights Size:** Trained checkpoints under `artifacts/models/` (`reranker_cfg_a`, `reranker_cfg_b`, `meeting_role_clf`) can be reproduced in ~12 minutes via the two training commands above if excluded from a compact ZIP, or hosted separately.

## Reused Libraries & AI Disclosure
- **Libraries:** FastAPI, Uvicorn, PyMuPDF (`pymupdf`), EasyOCR, `rank-bm25`, `faiss-cpu`, PyTorch (`2.14.1+cu126`), HuggingFace `transformers` & `huggingface_hub`, NetworkX, NumPy, Pandas, `psutil`, React, Vite, TypeScript, Tailwind CSS, `lucide-react`.
- **Pretrained Models:** `BAAI/bge-base-en-v1.5`, `cross-encoder/ms-marco-MiniLM-L-6-v2`, `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`, `microsoft/deberta-v3-small`.
- **AI Assistance:** Built individually with AI coding assistance for scaffolding, refactoring, UI layout, and drafting documentation. Every training run, metric, audit, and end-to-end verification was executed locally on this machine.

## Deliverables Inside Repo
- **Technical Report (≤ 2 pages):** `report/technical_report.pdf` (source: `report/technical_report.md`)
- **Handwritten Q1–Q10 Fact Sheet:** `report/handwritten_facts_sheet.md`
- **Master Execution Plan & Revision Log:** `VAIDH_MASTER_PLAN.md`
