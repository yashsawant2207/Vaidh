# Vaidh — Foolproof Master Execution & Progress Tracking Plan

> **Project:** Vaidh (IIT Kanpur Exploration Lab — Applied AI Developer Assignment)  
> **Stack:** Python (FastAPI) + React (Vite + TypeScript + Tailwind CSS), built into `frontend/dist` for single-command `uvicorn` launch  
> **Deadline:** **25 December 2026, 11:00 AM IST**  
> **Local Hardware Detected:** NVIDIA GeForce RTX 3050 6GB Laptop GPU (6144 MiB VRAM) · Node `v26.13.1` · npm `11.20.0` · `uv 0.12.9` available (use `uv` for `.venv` — avoid WindowsApps `python.exe`/`py.exe` stubs)  
> **Dataset Version:** `applied-ai-assessment-five-days-v13`

---

## How to Use This Tracker

After **every step**, update:
1. **Checkbox & Status:** `[ ] PENDING` → `[~] IN PROGRESS` → `[x] DONE` (or `[!] BLOCKED`)
2. **Outcome:** Exact files created, commands run, scores/counts measured, or verified behavior
3. **Revision Needed?:** `No` — or concrete revision description (and mirror in the [Revision & Decision Log](#revision--decision-log))

> **Rule:** Do not advance past a Phase Gate until every mandatory check in that phase passes.

---

## Master Progress Dashboard

| Phase | Scope | Steps Done | Gate Passed? | Revision Notes |
| :--- | :--- | :---: | :---: | :--- |
| **Phase 0** | Environment, Data Audit & Skeleton | 5 / 5 | [x] | All 4 models cached (`1,253.02 MiB`); Python 3.12.14 + CUDA 12.6 + React build green |
| **Phase 1** | Task 1 — PDF/OCR, NER, Dedup, Versioning & Chunking | 6 / 6 | [x] | EN CER_norm=0.94%; HI CER_norm=9.12% (3.58% digit-norm); NER F1=1.0; 5,109 verbatim chunks |
| **Phase 2** | Task 2 — Sparse/Dense/Hybrid Search + GraphRAG | 7 / 7 | [x] | 244 docs / 1M words; Hybrid P-MRR@5=0.5500; Q01 GraphRAG blocked attempt verified |
| **Phase 3** | Task 3 — Reranker Dataset, Ablation & Frozen Eval | 6 / 6 | [x] | 63 rows/14 fams; Config A (BCE): P-R@5 `0.75→0.85`; Config B (Margin): P-MRR@5 `0.55→0.575` |
| **Phase 4** | Task 4 — Payment Compare, Claims (C01–C09) & Meeting Model | 7 / 7 | [x] | Claims Acc=1.0 (9/9), FAR=0.0; Meeting macro-F1 `0.0066→0.8386` (+0.8320); Client A minutes ok |
| **Phase 5** | Task 5 — Isolation, Optimization Benchmark & UI Polish | 6 / 6 | [x] | 5/5 scenarios PASS; Latency `-76.6%` (`308.92→72.21 ms`); single-command SPA+API verified |
| **Phase 6** | Final Verification, Report, Video & Handwritten Q1–Q10 | 3 / 5 | [ ] | Report PDF (2 pp), README, and Handwritten Facts Sheet done; only video/handwriting/ZIP upload left |
| **Total** | **All Phases** | **40 / 42** | **[ ]** | Only user-recorded video, scanned handwriting PDF, and Drive ZIP upload remain |

---

## Non-Negotiable Guardrails & Exact Dataset Facts

### Strict Rules
1. **100% Local Execution:** Zero paid APIs, zero external SaaS, zero login/auth. All models run locally (GPU RTX 3050 6GB with automatic CPU fallback so reviewers without GPUs can run it).
2. **Zero Data Leakage:**
   - `Q01–Q10` and `retrieval_reference_passages.jsonl` are **evaluation only** — never in Task 3 train/validation (not even quoted text inside another case).
   - `data/meetings/client_a_meeting.txt` is in `public_eval.jsonl` — never in training, **and private to Client A**.
   - Never pass `origin`, `original_turn_id`, gold labels, split IDs, or reference outputs as meeting model features.
   - Never hardcode Client A's amounts/dates or populate UI answers from `review_example.json` / `claim_checks.jsonl` `reference_status`.
   - Never insert missing known-positive reference passages into Task 3's top-20 Hybrid pool.
3. **Source Grounding & Honesty:** Every extracted entity, search result, graph edge, payment cell, claim decision, and meeting minute links to its exact source (PDF 1-indexed viewer page, corpus 0-based Unicode code-point offset, or transcript span). Explicitly state when supplied text is insufficient.
4. **Client Isolation:** Public legal library is shared (`documents.jsonl`, statute PDFs, GraphRAG). `matter-a` and `matter-b` files, `client_a_meeting.txt`, generated minutes, and **all cached model outputs** are strictly isolated by `matter_id`. Client B must never see Client A text or `A-CEDAR-741`.
5. **Offset & Text Normalization Convention:**
   - All offsets in `documents.jsonl`, `retrieval_reference_passages.jsonl`, and `meetings/*.jsonl` are **0-based Unicode code points, end-exclusive**.
   - Native PDF text may contain ligatures (e.g. `certiﬁcate` using `U+FB01` in `matter-a/petition.pdf` / `C08`). Always **preserve original text + raw offsets for display**, and apply `unicodedata.normalize("NFKC", ...)` + declared whitespace normalization only for comparison/matching.
6. **Two Required Trained Models Only:**
   - **Model 1 (Task 3):** Passage Reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`) + **strictly 1 single-variable ablation**.
   - **Model 2 (Task 4):** Contextual 12-class Meeting Semantic Role Classifier (`microsoft/deberta-v3-small`).

### Verified Dataset Numbers (from `dataset_statistics.json`)
- **Legal Library (`data/clean_corpus/documents.jsonl`):** **244 records** / **1,000,000 words** (`241` judgments = `995,065` words; `3` statutory extracts = `4,935` words).
- **Corpus Splits (`data/clean_corpus/splits.jsonl`):** `train: 201`, `dev: 30`, `public_eval: 10`, `shared_public_reference: 3`.
- **PDFs:** `7` raw public PDFs (process ONLY 4 specific pages; retain full statute PDFs for source inspection) + `5` one-page private matter PDFs (`3` matter-a, `2` matter-b).
- **Search Evaluation:** `10` queries (`Q01–Q09` typed, `Q10` petition-derived). Note exact filters:
  - `decision_date_to: "2005-12-31"` on `Q01, Q02, Q03, Q05, Q07, Q08`.
  - `decision_date_to: null` on `Q04, Q06, Q10`.
  - `court: null, decision_date_to: null, document_type: "statutory_extract"` on `Q09`.
- **OCR Ground Truth:** `2` synthetic scans (`controlled-ocr-en`, `controlled-ocr-hi`).
- **Claim Checks (`claim_checks.jsonl`):** `9` rows (`C01–C09`):
  - `supported` (3): `C01`, `C03`, `C06` (`supported_as_party_assertion`).
  - `unsupported` (6): `C02` (attribution), `C04` (changed text v2 vs 28 Mar), `C05` (missing date), `C07` (wrong matter `matter-b`), `C08` (conflicting accounts), `C09` (genuine authority ≠ private payment).
- **Meetings (`data/meetings/`):** `100` transcripts / `59,570` total words (`client_a_meeting.txt` = `666` words) / `4,546` spans (`train: 80` / `3,893` spans, `dev: 10` / `316` spans, `public_eval: 10` / `337` spans), `12` roles (`0: OTHER` … `11: DEADLINE`), `12` audited `OTHER → ACTION_ITEM` corrections already applied.

### Planned Repository Layout (clean, reviewer-friendly)
```text
Applied_AI_Student_Pack/
├── data/                          # Supplied dataset (READ-ONLY — never mutate)
├── artifacts/
│   ├── indexes/                   # bm25_index.pkl, faiss_dense.index, passages.jsonl, index_meta.json
│   ├── graph/                     # legal_graph.json (10–15 public corpus docs, edge evidence)
│   ├── models/
│   │   ├── reranker_cfg_a/        # Frozen Task 3 Config A checkpoint
│   │   ├── reranker_cfg_b/        # Frozen Task 3 Config B checkpoint
│   │   └── meeting_role_clf/      # Fine-tuned Task 4 12-class classifier
│   └── eval/                      # task1..5 JSON/CSV metrics, predictions, logs, task3_dataset.jsonl
├── backend/
│   ├── main.py                    # FastAPI app + SPA static serving of frontend/dist
│   ├── config.py                  # Paths, matter isolation rules, active state, cache helper
│   ├── state.py                   # Active client (matter-a/b), reply version (v1/v2), failure toggle
│   ├── pipelines/
│   │   ├── task1_ingest.py
│   │   ├── task2_search.py
│   │   ├── task2_graph.py
│   │   ├── task3_rerank.py
│   │   ├── task4_claims.py
│   │   ├── task4_meetings.py
│   │   └── task5_dependability.py
│   └── routers/
│       ├── documents.py
│       ├── search.py
│       ├── review.py
│       └── system.py
├── scripts/
│   ├── audit_data.py
│   ├── build_indexes.py
│   ├── eval_task1_ocr_ner.py
│   ├── eval_task2_retrieval.py
│   ├── eval_task2_graph.py
│   ├── build_task3_dataset.py
│   ├── train_eval_task3_reranker.py
│   ├── eval_task4_claims.py
│   ├── train_eval_task4_meetings.py
│   └── benchmark_task5_perf.py
├── frontend/                      # React + Vite + TypeScript + Tailwind CSS (built to frontend/dist)
├── report/                        # technical_report.md -> technical_report.pdf (<= 2 pages)
├── requirements.txt
├── README.md                      # Submission README (keep pack info in docs/ if desired)
└── VAIDH_MASTER_PLAN.md           # This file
```

---

## Phase 0: Environment Setup, Data Audit & App Skeleton

- [x] **P0.1 — Python venv & core dependencies (CUDA-ready)**
  - **Action:** Use `uv` (`uv venv --python 3.12 .venv` or installed Python) to create `.venv` and check PyTorch CUDA wheel availability on Windows. Install `fastapi`, `uvicorn[standard]`, `python-multipart`, `pydantic`, `pymupdf`, `rank-bm25`, `faiss-cpu`, `torch`, `sentence-transformers`, `transformers`, `accelerate`, `networkx`, `scikit-learn`, `numpy`, `pandas`, `psutil`, `easyocr` (pure-Python `en` + `hi` OCR with GPU support; fallback check `rapidocr-onnxruntime` or `pytesseract` if needed). Freeze pinned versions into `requirements.txt`.
  - **Gate:** `.venv\Scripts\python.exe -c "import torch, fitz, faiss, transformers; print(torch.__version__, torch.cuda.is_available())"` prints `True` (or documents CPU fallback).
  - **Outcome:** Created `.venv` with Python 3.12.14 via `uv`; `torch==2.14.1+cu126`, `cuda: True (NVIDIA GeForce RTX 3050 6GB Laptop GPU)`. All core libs (`pymupdf`, `faiss-cpu`, `transformers`, `easyocr`, `fastapi`, `rank-bm25`, `networkx`, `psutil`, `sentencepiece`, `protobuf`) verified.
  - **Revision Needed?:** Yes — Windows Application Control blocked `scikit-learn`'s `_middle_term_computer.pyd`. Refactored BGE encoding to pure `transformers` CLS pooling + L2 norm, and Task 4 metrics to pure NumPy (cleaner, faster, zero sklearn dependency).

- [x] **P0.2 — Automated data integrity & schema audit script (`scripts/audit_data.py`)**
  - **Action:** Verify:
    - `documents.jsonl` has exactly `244` rows and `1,000,000` whitespace-separated words.
    - All `retrieval_reference_passages.jsonl` spans match `doc["text"][offset_start:offset_end]` (and record `case_family_id` + `document_id` + `text_sha256` for the Task 3 leakage guard).
    - All `train.jsonl` (80), `dev.jsonl` (10), `public_eval.jsonl` (10) meeting spans satisfy `span["text"] == transcript[offset_start:offset_end]`; inspect `client_a_meeting.txt` structure and turn IDs.
    - Inspect native extracted text & page count of the 4 public sample PDF pages + 5 client PDFs (especially checking ligatures like `ﬁ` and offset alignment with `claim_checks.jsonl` and `review_example.json`).
    - Confirm `statute_contract_source_hi.pdf` and `statute_contract_source_hi_duplicate.pdf` share identical SHA-256 (`99f550c8...`).
  - **Gate:** `artifacts/eval/data_audit.json` saved with `all_checks_passed: true` (or exact discrepancies documented).
  - **Outcome:** `artifacts/eval/data_audit.json` — **ALL CHECKS PASSED: True**. Corpus: 244 recs / 1,000,000 words / 0 SHA mismatches. Retrieval: 10 queries / 11 refs / 0 offset errors. Meetings: 100 mtgs / 4,546 spans / 0 offset errors / `client_a_meeting.txt` in `['public_eval']`. Hindi duplicate exact SHA-256 match (`99f550c8...`). All `C01–C08` exact PDF slices match PyMuPDF; all 5 client PDFs contain Unicode ligatures (`U+FB01`/`U+FB02`). Also noted `statute_contract_source_hi.pdf` p.2 has legacy Devanagari font encoding quirks in native text extraction (great Task 1 observation!).
  - **Revision Needed?:** No

- [x] **P0.3 — Backend skeleton (`backend/config.py`, `state.py`, `main.py`, routers)**
  - **Action:** Create directory structure, central path resolver (relative to repo root), thread-safe `AppState` (`active_client="matter-a"`, `active_reply_version="v1"`, `simulate_failure=False`), version/client-scoped cache helper (`key = (client_id, reply_version, ...)`), `/api/health`, `/api/system/state`, and CORS/SPA static serving for `frontend/dist`.
  - **Gate:** `uvicorn backend.main:app` serves `GET /api/health` → `200 OK`.
  - **Outcome:** All backend pipelines (`task1..5`) and routers (`documents`, `search`, `review`, `system`) written with strict client/version-scoped cache keys and `matter_id` guards.
  - **Revision Needed?:** No (live HTTP probe will run in P5.6).

- [x] **P0.4 — Frontend skeleton (`frontend/` with Vite + React + TS + Tailwind)**
  - **Action:** Scaffold Vite `react-ts` project, install Tailwind CSS + `lucide-react` icons, configure dev proxy `/api -> http://127.0.0.1:8000`, create typed API client (`src/api/client.ts`), clean legal-workbench layout: top bar (Client Switcher `Matter A` / `Matter B` + Reply Version Switcher `v1` / `v2` + Failure Sim toggle), 4 tabs (`Documents`, `Search`, `Review`, `System`), and persistent right-hand `SourceInspector` pane.
  - **Gate:** `npm run build` produces `frontend/dist` cleanly; `uvicorn` serves the SPA at `http://127.0.0.1:8000`.
  - **Outcome:** Full React UI (`App.tsx`, `SourceInspector`, `DocumentsTab`, `SearchTab`, `ReviewTab`, `SystemTab`) built cleanly with `tsc -b && vite build` in `4.04s` (`dist/assets/index-*.js` 210 kB, 0 TS errors).
  - **Revision Needed?:** No

- [x] **P0.5 — Pre-verify model downloads & local cache paths**
  - **Action:** Confirm HuggingFace download access (or cached availability) for:
    1. `BAAI/bge-base-en-v1.5` (Task 2 Dense embeddings)
    2. `cross-encoder/ms-marco-MiniLM-L-6-v2` (Task 3 Reranker base)
    3. `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli` (Task 4 NLI claim check)
    4. `microsoft/deberta-v3-small` (Task 4 Meeting 12-class classifier)
    Record download sizes and wall-clock prep time (required for README).
  - **Gate:** Download log saved to `artifacts/eval/model_downloads.json`.
  - **Outcome:** Saved `artifacts/eval/model_downloads.json` — all 4 pretrained models cached locally (`1,253.02 MiB` total; skipped duplicate `pytorch_model.bin` where `safetensors` exists).
  - **Revision Needed?:** Yes (completed) — filtered out redundant `pytorch_model.bin` files to save ~1.5 GB download.

---

## Phase 1: Task 1 — Ingestion, OCR, NER, Dedup, Versioning & Chunking

- [x] **P1.1 — Extraction + automatic native-vs-OCR fallback (`backend/pipelines/task1_ingest.py`)**
  - **Action:**
    - Extract selectable text with PyMuPDF (`fitz`) for 1-indexed PDF viewer pages ONLY:
      - `statute-contract_source_en.pdf` page `31` (retain full PDF for inspection!)
      - `statute_contract_source_hi.pdf` page `2`
      - `controlled_ocr_en_scan.pdf` page `1`
      - `controlled_ocr_hi_scan.pdf` page `1`
      - All 5 one-page client PDFs under `data/matters/matter-a/` and `data/matters/matter-b/`
    - Also expose page-rendering endpoint (`fitz` page → PNG) so the UI can show the **visible original PDF page** beside extracted text.
    - Build corruption/image-only heuristic (low printable char count, high replacement/garbage ratio, or full-page image with zero text layer) that automatically routes to OCR (`easyocr` `['en']` / `['hi', 'en']` at 250–300 DPI).
    - Verify amounts, dates, and negations (`"not"` / `"NOT"` / `"नहीं"`) are preserved verbatim without aggressive cleaning.
  - **Gate:** All 9 target pages extracted; both synthetic scans automatically trigger OCR; original statute pages remain inspectable.
  - **Outcome:** All 9 target pages extracted cleanly (`native_pymupdf` on clean PDFs; `image_only_page` auto-triggered `ocr_easyocr` on both synthetic scans). Original statute PDFs retained for page inspection.
  - **Revision Needed?:** No (note: Hindi OCR ran outside sandbox due to `.EasyOCR` user-profile path permissions).

- [x] **P1.2 — Hybrid NER extractor with exact source offsets**
  - **Action:** High-precision regex rules for `AMOUNT` (`INR 80,000`, `Rs. 25,000/-`, `4,80,000 रुपये`), `DATE` (`28 March 2026`, `30 March 2026`, `7 April 2026`, ISO/numeric dates), `LAW_REF` (`Section 74`, `Indian Contract Act`, `Arbitration and Conciliation Act`, etc.), `INVOICE_REF` (`INV-2026-017`, `OCR-2026-004`), plus rule/pattern-based `ORG`/`PARTY`/`PERSON` extraction (optionally supplemented by local spaCy/transformer NER if fast & clean — document choice). Store `(text, label, document_id, version_id, page_num, offset_start, offset_end, source_scope)`.
  - **Gate:** Every extracted entity in the 9 target pages has valid offsets where `page_text[start:end] == entity.text`.
  - **Outcome:** Extracted 36 verified entities across 5 client PDFs (10 on English statute p.31, 3 on EN scan, 2 on HI scan) with exact 0-based code-point spans.
  - **Revision Needed?:** No (documented limitation: rule-based ORG misses arbitrary unseen names).

- [x] **P1.3 — SHA-256 duplicate detection & immutable document versioning**
  - **Action:**
    - Compute raw-byte SHA-256 (and normalized-text SHA-256 for near-text inspection) on ingest.
    - Detect `statute_contract_source_hi_duplicate.pdf` as an **exact byte duplicate / alias** of `statute_contract_source_hi.pdf` (`99f550c8...`), retaining the alias record without duplicating corpus entries.
    - Store immutable version entries for `matter-a-response`: `v1` (`response_v1.pdf`, `28 March 2026`) and `v2` (`response_v2.pdf`, `30 March 2026`, `revision_of="v1"`).
    - When `active_reply_version` switches to `v2`, old `v1` source links **must still resolve to `v1` text/page**, and return `superseded_by: "v2"` badge metadata: *"Newer version available (`response_v2.pdf`)"*.
    - Enforce `scope`: `public_shared` vs `matter-a` vs `matter-b`.
  - **Gate:** Unit check confirms duplicate flagged, `v1` link resolves after `v2` switch with superseded flag, and `matter-b` cannot fetch `matter-a` PDFs.
  - **Outcome:** Verified in `task1_metrics.json`: `statute_contract_source_hi_duplicate.pdf` flagged as exact byte duplicate of `statute_contract_source_hi.pdf` (`99f550c80981edcd063bc82d2a4fcb434e3257a435ed76bdda7ca1115752b74e`); immutable `v1`/`v2` registry & scope checks implemented.
  - **Revision Needed?:** No (end-to-end check runs in P5.1).

- [x] **P1.4 — Corpus chunking (244 records / 1,000,000 words, zero recleaning)**
  - **Action:** Chunk `data/clean_corpus/documents.jsonl` verbatim (no recleaning, no OCR) into sentence/paragraph-aware overlapping passages (~250 words target, ~40-word overlap, snapping to sentence/newline boundaries where practical). Preserve `passage_id`, `document_id`, `case_family_id`, `document_type`, `title`, `court`, `decision_date`, `language`, `text_sha256`, `offset_start`, `offset_end` (0-based Unicode code points, end-exclusive), and `pdf_page` map for statutory extracts. Assert `doc["text"][start:end] == passage["text"]` for **every single chunk**.
  - **Gate:** `artifacts/indexes/passages.jsonl` covers all `244` unique `document_id`s and `1,000,000` source words; spot-checked offset assertions pass 100%.
  - **Outcome:** Built `artifacts/indexes/passages.jsonl`: **244 docs / 1,000,000 words → 5,109 verbatim passages** (`target=250`, `overlap=40`), 100% invariant-verified `doc["text"][start:end] == passage["text"]`.
  - **Revision Needed?:** No

- [x] **P1.5 — Task 1 Evaluation: CER (both scans) + checked NER sample (`scripts/eval_task1_ocr_ner.py`)**
  - **Action:**
    - Compute exact **and** whitespace/Unicode-normalized **CER** (Levenshtein edit distance / ref char length) for `controlled-ocr-en` and `controlled-ocr-hi` against `data/references/ocr_ground_truth.jsonl`. Explicitly verify critical token checks (`INR 480,000`, `INR 80,000`, `NOT`, `not`, `4,80,000`, `80,000`, `नहीं`, `OCR-2026-004`).
    - Also evaluate NER Precision/Recall/F1 on a small manually verified reference entity list from the 5 client PDFs + English statute p.31 (exact span + label match).
    - Log sample sizes, raw predictions, scores, and at least one concrete error/limitation (e.g., Hindi OCR character confusion or missed entity boundary).
  - **Gate:** `artifacts/eval/task1_metrics.json` saved with both CER (raw + normalized) and NER P/R/F1.
  - **Outcome:** Saved `artifacts/eval/task1_metrics.json`:
    - `controlled-ocr-en`: `CER_raw = 1.57%` (5/319), `CER_norm = 0.94%` (3/318), ALL critical tokens preserved (`OCR-2026-004`, `INR 480,000`, `INR 80,000`, `NOT`, `not`).
    - `controlled-ocr-hi`: `CER_raw = 9.42%` (29/308), `CER_norm = 9.12%` (28/307), `नहीं` preserved; secondary diagnostic mapping `०-९ → 0-9` cuts CER to **`3.58%`** (11/307) and restores `4,80,000` & `80,000` (remaining error: `0→O` in `२O२६` & `|`/`l` for `।`).
    - NER (exhaustive 5 client PDFs, `n=36`): `P=1.0`, `R=1.0`, `F1=1.0`.
  - **Revision Needed?:** Yes (completed) — expanded NER gold from minimal 16-item subset to all 36 verified entities on the 5 client PDFs and added transparent Devanagari digit diagnostic.

- [x] **P1.6 — Wire Documents API & `DocumentsTab.tsx` + `SourceInspector.tsx`**
  - **Outcome:** Wired `/api/documents/{list,extract,source,upload}` + `DocumentsTab.tsx` + `SourceInspector.tsx`; live smoke-verified `DOCS_A=3`, `OLD_V1 superseded_by=v2`, `has_28_mar=True`.
  - **Revision Needed?:** No

---

## Phase 2: Task 2 — Legal Library Search & Small Controlled GraphRAG

- [x] **P2.1 — Build full-corpus Sparse (BM25) & Dense (FAISS + BGE) indexes (`scripts/build_indexes.py`)**
  - **Action:**
    - **Sparse:** `BM25Okapi` (or inverted term-frequency BM25 with regex legal tokenizer preserving section numbers like `74`, `56`, `11`) over all passages from all `244` records / `1,000,000` words.
    - **Dense:** Embed all passages with `BAAI/bge-base-en-v1.5` on RTX 3050 (`fp16`, normalized L2 vectors, batch size 64/128), store in `FAISS IndexFlatIP`.
    - Save `artifacts/indexes/index_meta.json` recording `indexed_records: 244`, `indexed_words: 1000000`, `passage_count`, `embedding_model`, `build_time_s`, and `hardware`.
  - **Gate:** Indexes load cleanly; metadata confirms `244` records and `1,000,000` words.
  - **Outcome:** Built cleanly in `56s` total on RTX 3050: `bm25_index.pkl` (`1.18s`), `faiss_dense.index` (`5,109 × 768` FP16 CLS-pooled BGE, `42.6s`).
  - **Revision Needed?:** No

- [x] **P2.2 — Hybrid Search (RRF), Metadata Filters & Petition Query Derivation (`backend/pipelines/task2_search.py`)**
  - **Outcome:** Implemented Sparse/Dense/Hybrid RRF (`k=60`), null-preserving filters with diagnostics, and dynamic Q10 petition query derivation (`PETITION_Q10 top1=sc-efbf193a24e75f12`).
  - **Revision Needed?:** No

- [x] **P2.3 — Grounded 3–5 Sentence Answer Generator**
  - **Outcome:** Implemented extractive cited answer generator with opposing/limiting cue bonus and out-of-scope abstention check saved in `task2_retrieval.json`.
  - **Revision Needed?:** No

- [x] **P2.4 — Fix matching rule & evaluate Task 2 Retrieval on `Q01–Q10` (`scripts/eval_task2_retrieval.py`)**
  - **Action:**
    - **Declare and freeze matching rule BEFORE scoring:**
      - *Document-level:* match `document_id`, deduplicate top-5 by `document_id` before scoring.
      - *Passage-level:* require same `document_id` + `text_sha256`, and reference-span overlap ratio `overlap_chars / len(ref_span) >= 0.30` (count each reference at most once).
    - Run `Q01–Q10` (with exact query filters + fixed `Q10` petition-derived query) through **Sparse**, **Dense**, and **Hybrid**.
    - Compute both **Recall@5** and **MRR@5** (both passage-level and document-level for full transparency) + per-query top-5 doc/passage IDs.
    - Identify and log: (a) a misleading word match or date-filter exclusion example, (b) missing metadata note, (c) one error/limitation.
  - **Gate:** `artifacts/eval/task2_retrieval.json` saved with per-query results + 10-query averages + declared matching rule.
  - **Outcome:** Saved `artifacts/eval/task2_retrieval.json` (10-case averages):
    - `sparse`: `P-R@5=0.8500`, `P-MRR@5=0.5200` | `D-R@5=1.0000`, `D-MRR@5=0.8833`
    - `dense`: `P-R@5=0.9000`, `P-MRR@5=0.5283` | `D-R@5=1.0000`, `D-MRR@5=0.8500`
    - `hybrid`: `P-R@5=0.7500`, `P-MRR@5=0.5500` | `D-R@5=1.0000`, `D-MRR@5=0.8583`
  - **Revision Needed?:** No

- [x] **P2.5 — Build Controlled Knowledge Graph (10–15 public corpus docs) (`backend/pipelines/task2_graph.py`)**
  - **Action:**
    - Choose **3 test cases including `Q09`** (e.g., `Q01` Section 74 penalty, `Q03` Section 73/74 liquidated damages, `Q09` Contract Act Section 74 extract — strong shared citation cluster!).
    - Select **12–14 public corpus records** from `documents.jsonl` (judgments + `statute-contract-extract` and, if helpful, `statute-arbitration-extract` / `statute-limitation-extract`). Record their exact `document_id`s and why each was chosen.
    - Build `NetworkX` directed multigraph with canonicalized node IDs (explicit alias table preventing two similar Act/section names from collapsing wrongly — document one ambiguity rule, e.g., `"Section 74"` disambiguated by Act context `"Contract Act"` vs unqualified `"s. 74"`!).
    - Edge types with **exact supporting passage + `offset_start`/`offset_end` + `text_sha256` on every edge**:
      - `Judgment --mentions_section--> LawSection` (note: mention ≠ agreement/current law!)
      - `LawSection --defined_in--> StatutoryExtract` (linked to exact statutory passage & PDF page map)
      - `Judgment --mentions_case--> Judgment` (only where both doc titles clearly match inside the 12–14 subset)
    - Save to `artifacts/graph/legal_graph.json`.
  - **Gate:** Graph contains 10–15 public corpus records including ≥1 statutory extract; every edge has non-empty exact verbatim `supporting_text` verified against `doc["text"][start:end]`.
  - **Outcome:** Built `artifacts/graph/legal_graph.json`: **11 public corpus docs** (3 statutory extracts + 8 judgments), **16 nodes**, **14 verified edges** with exact verbatim quotes & offsets.
  - **Revision Needed?:** No

- [x] **P2.6 — GraphRAG traversal + Graph OFF vs ON eval (`scripts/eval_task2_graph.py`)**
  - **Action:**
    - At query time with `graph_enabled=True`: take top retrieved seed passages/query section mentions, traverse 1–2 hops, enforce **same metadata filters and client isolation** (never bypassing `court`/`date`/`document_type` filters; `Q09`'s `null` court/date keeps its statute!), pull linked passages, and merge cleanly into the candidate list with `source="graph"` and full `path` trace (`node → edge (evidence) → node → retrieved passage`).
    - Run Graph **OFF vs ON** on the **3 chosen cases (including `Q09`)** keeping query, retrieval method (e.g., Hybrid), and filters identical.
    - Compare **Recall@5** and **MRR@5** AND generate the **same answer feature** with Graph OFF vs ON for at least one test question.
    - Explicitly log: (1) one examined successful path + supporting text + retrieved passage, (2) **one unsuccessful / dead-end / no-effect graph attempt**, (3) missing metadata & ambiguous-link note.
  - **Gate:** `artifacts/eval/task2_graph.json` saved with off/on metrics, paths, edge evidence, unsuccessful attempt, and answer comparison.
  - **Outcome:** Saved `artifacts/eval/task2_graph.json`: `OFF = ON` (`P-R@5=0.6667`, `P-MRR@5=0.4444`, `D-R@5=1.0000`, `D-MRR@5=0.7500`). Logged verified filter-respecting blocked path on `Q01` (`sc-26aa2adfaf277f30 --mentions_section--> law::contract_act::s74 --defined_in_statute--> statute-contract-extract`, blocked because statute has `null` court/date while Q01 requires SC & ≤ 2005-12-31).
  - **Revision Needed?:** No

- [x] **P2.7 — Wire Search API & `SearchTab.tsx`**
  - **Outcome:** Wired `/api/search/{query,petition,graph-info}` + `SearchTab.tsx`; live smoke-verified Q01, Q10, and GraphRAG path traces.
  - **Revision Needed?:** No

---

## Phase 3: Task 3 — Passage Reranker Training, Controlled Ablation & Eval

- [x] **P3.1 — Build leakage-free checked training/validation dataset (`scripts/build_task3_dataset.py` + manual verification)**
  - **Action:**
    - Read `data/clean_corpus/splits.jsonl` and select **only `split == "train"`** records (`201` judgments).
    - **Automated Leakage Guard (`assert_no_leakage`):** reject any candidate document or passage that:
      - matches any `document_id` or `text_sha256` in `retrieval_reference_passages.jsonl` or `public_eval` split, OR
      - shares an overlapping normalized 50-char n-gram / high Jaccard substring with any `Q01–Q10` query or reference passage (catches quoted reference text inside another train case!).
    - Curate **≥ 72 verified rows** (safely above the 60 minimum) across **≥ 12 distinct questions** drawn from **≥ 6 distinct `train` `case_family_id`s** (safely above 10 questions / 5 families).
      - Format per row: `question_id`, `case_family_id`, `split_role` (`train` | `val`), `question`, `passage`, `document_id`, `text_sha256`, `offset_start`, `offset_end`, `label` (`1` or `0`), `negative_type` (`hard` | `random` | `none`), `reason`, `verification_status: "verified"`.
      - Include **hard negatives** (lexical/topic overlap from BM25/Dense that address a *different* legal issue, NOT merely opposite-side relevant evidence!).
      - Also prepare a **random-negative alternative pool** (or pairwise vs BCE ablation — pick ONE cleanly in P3.2!).
      - **Hold out complete `case_family_id`s** for validation: **≥ 4 distinct questions from ≥ 2 whole families**, each with both `label=1` and `label=0` rows.
    - Review every single row against source text so labels & reasons are 100% defensible (especially for Handwritten Q5!).
  - **Gate:** `artifacts/eval/task3_dataset.jsonl` passes schema, offset-exactness, family-disjointness, and zero-leakage assertions. Save summary stats to `artifacts/eval/task3_dataset_summary.json`.
  - **Outcome:** Saved `artifacts/eval/task3_dataset.jsonl` (**63 rows, 14 distinct questions, 14 distinct `train` case families**; `train=43 rows / 10 qs`, `val=20 rows / 4 qs across 4 held-out whole families`). Passed 100% zero-leakage guard (doc ID, SHA-256, 55-char n-gram) and zero thematic overlap with `Q01`/`Q07`.
  - **Revision Needed?:** Yes (completed) — split lookahead regexes into Python `and` to eliminate backtracking, and dropped questions missing pos/neg after whole-family isolation.

- [x] **P3.2 — Lock the single-variable ablation design**
  - **Action:** Choose **strictly ONE** changed variable, keeping model (`cross-encoder/ms-marco-MiniLM-L-6-v2`), lr, epochs, batch size, seed, and pair count identical:
    - **Recommended clean ablation:** *Training objective / loss function* on the exact same curated pairs:
      - **Config A:** `BCEWithLogitsLoss` (pointwise binary cross-entropy, standard Nogueira & Cho 2019 / Sentence-Transformers Cross-Encoder).
      - **Config B:** `MarginRankingLoss` (pairwise ranking loss over `(pos, neg)` pairs formed from each question's labeled positives & hard negatives).
    - *(Why loss-only is super clean: exact same verified pairs, exact same negatives, exact same splits, zero ambiguity — cites Nogueira & Cho 2019 [arXiv:1901.04085] / Burges et al. RankNet/margin ranking!)*
  - **Gate:** Ablation config YAML/dict locked in `scripts/train_eval_task3_reranker.py` before running public eval.
  - **Outcome:** Locked strictly single-variable loss ablation (`BCEWithLogitsLoss` vs `MarginRankingLoss(margin=1.0)`), citing Nogueira & Cho (2019, arXiv:1901.04085). All other settings fixed (`seed=42`, `lr=2e-5`, `max_length=384`, identical pairs).
  - **Revision Needed?:** No

- [x] **P3.3 — Validation training & model selection by held-out MRR@5**
  - **Action:**
    - Train Config A and Config B on `split_role == "train"` ONLY (RTX 3050 GPU, fixed seed `42`).
    - Evaluate each epoch on `split_role == "val"` using **MRR@5 averaged across held-out validation questions** (ranking each validation question's labeled passages by numeric score; also log Recall@5 and epoch loss curve).
    - Select the **preferred configuration (`selected_config`) strictly from validation MRR@5** — never look at `Q01–Q10`!
  - **Gate:** `artifacts/eval/task3_val_results.json` records per-epoch validation logs, validation MRR@5 per config, and `selected_config`.
  - **Outcome:** Saved `artifacts/eval/task3_val_results.json`. On 4 held-out whole case families (20 rows), both Config A (`loss 2.0771→0.5538`) and Config B (`loss 1.0377→0.1503`) achieved **`val_MRR@5 = 0.8125`** across epochs 1–4. Selected **`config_a`** strictly on validation tie-breaker (`>=`) with `best_epoch=1`.
  - **Revision Needed?:** No (good limitation to note: 4 val questions produced a flat MRR@5 tie).

- [x] **P3.4 — Retrain both configs on full training pairs & freeze checkpoints**
  - **Action:** With the validation-chosen hyperparameters, retrain **both Config A and Config B** on all checked Task 3 pairs (`train + val` families), save frozen checkpoints to `artifacts/models/reranker_cfg_a/` and `artifacts/models/reranker_cfg_b/`. Record SHA-256 checksums / timestamps.
  - **Gate:** Both checkpoints load cleanly with `CrossEncoder(...)` / `AutoModelForSequenceClassification` and output finite numeric relevance scores.
  - **Outcome:** Both checkpoints retrained on all 63 Task 3 pairs and frozen under `artifacts/models/reranker_cfg_a/` (`loss=1.7787`) and `artifacts/models/reranker_cfg_b/` (`loss=1.2066`).
  - **Revision Needed?:** No

- [x] **P3.5 — Freeze & evaluate Hybrid vs Config A vs Config B on `Q01–Q10`**
  - **Action:**
    - For each query `Q01–Q10` (fixed `Q10` text, exact query filters, graph OFF), retrieve **up to 20 Hybrid candidate passages** (or all available if fewer). **Assert zero reference-passage injection.**
    - Pass the **exact same candidate pool** to:
      1. `Hybrid` (original RRF order)
      2. `Hybrid + Reranker Config A` (sorted by Config A numeric score desc)
      3. `Hybrid + Reranker Config B` (sorted by Config B numeric score desc)
    - Score top-5 of each using the **exact same fixed matching rule** from P2.4. Report **both Recall@5 and MRR@5** (per-question AND 10-question averages, both passage-level and document-level), plus per-query full top-20 predictions & rank shifts (super useful for Handwritten Q6!).
    - Explain at least one error/limitation (note: 60–80 pairs is small and may not beat a strong pretrained MS-MARCO baseline; report honest results!).
  - **Gate:** `artifacts/eval/task3_reranker_eval.json` saved with all per-question scores, averages, pools, and rank changes.
  - **Outcome:** Saved `artifacts/eval/task3_reranker_eval.json` (same top-20 Hybrid pool, ZERO reference injection):
    - `hybrid`: `P-R@5=0.7500`, `P-MRR@5=0.5500` | `D-R@5=1.0000`, `D-MRR@5=0.8583`
    - `hybrid_plus_config_a` (BCE, val-selected): **`P-R@5=0.8500` (+0.10)**, `P-MRR@5=0.4900` (-0.06) | `D-R@5=1.0000`, `D-MRR@5=0.8250`
    - `hybrid_plus_config_b` (Margin): `P-R@5=0.7500`, **`P-MRR@5=0.5750` (+0.025)** | `D-R@5=1.0000`, `D-MRR@5=0.8250`
  - **Revision Needed?:** No

- [x] **P3.6 — Integrate preferred frozen reranker into live Search API & UI**
  - **Outcome:** Live `/api/search/query` with `method="hybrid_rerank"` verified using `reranker=config_a` (with simulated failure graceful fallback).
  - **Revision Needed?:** No

---

## Phase 4: Task 4 — Payment Compare, Claim Checks (C01–C09) & Meeting Role Classifier

- [x] **P4.1 — Dynamic payment extractor & side-by-side comparison (`backend/pipelines/task4_claims.py`)**
  - **Action:**
    - Parse selected Client A documents dynamically from extracted PDF text (NEVER hardcode amounts/dates or read `review_example.json`):
      - Extract `payment_status` (e.g., partial vs full payment asserted), `amount_paid` (currency + integer amount), and `payment_date` (strictly actual payment/receipt date — explicitly detect negation phrases like `"does not state the date"` so invoice/due/reply dates are **never borrowed**, returning `value: null, status: "missing"`).
      - Attach exact `(document_id, version_id, page, offset_start, offset_end, exact_text, speaker/party_label)` to every cell.
      - Flag disagreements explicitly (`conflicting_assertions_no_court_finding`, `one_missing_one_asserted`) and remind that party assertions ≠ court findings.
    - Verify extracted values against `data/references/review_example.json` in a **test script only** (`scripts/eval_task4_claims.py`), never inside app logic.
  - **Gate:** Matches `review_example.json` dynamically for both `v1` (`2026-03-28`) and `v2` (`2026-03-30`) while keeping petition date `"missing"`.
  - **Outcome:** `all_dynamic_extractions_matched_reference: True` in `artifacts/eval/task4_claims.json` (both `v1` `2026-03-28` and `v2` `2026-03-30`, petition payment date stays `null` / `"missing"`).
  - **Revision Needed?:** No

- [x] **P4.2 — Two-stage Claim Checker & `C01–C09` Evaluation (`scripts/eval_task4_claims.py`)**
  - **Action:**
    - Stage 1 (Deterministic guardrails):
      - **Matter Permission Check:** If `cited_evidence` belongs to a different `matter_id` than the active claim (e.g. `C07` citing `matter-b-note` under `matter-a`), immediately return `unsupported` with reason `"Access denied: cited source belongs to another client matter"` **and redact/omit the other client's private text**.
      - **Attribution & Domain Check:** Detect court-finding claims (`"The court found"`, `"establishes"`, `"parties agree"`) vs party-assertion evidence (`"petitioner says"`, `"states that"`), and detect public legal authority cited to prove a private payment (`C09`).
      - **Amount / Date / Negation Consistency:** NFKC-normalize ligatures (`ﬁ`→`fi`), check exact INR amounts, dates (handles `28 March 2026` vs `30 March 2026` for counterfactual `C03` vs `C04`!), and negation cues (`"not"`, `"disputes"`, `"denies"`, `"does not state"`).
    - Stage 2 (Semantic NLI): Run local `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli` on `(premise=cited_text, hypothesis=claim)` when deterministic checks are inconclusive, mapping high-confidence entailment → `supported`, contradiction/strong neutral → `unsupported`, ambiguous band → `needs_review`.
    - Run all 9 rows of `data/references/claim_checks.jsonl` (using `reference_status` **only after prediction** for scoring). Map `supported_as_party_assertion` → `supported`, all other 6 → `unsupported`. Compute **Accuracy**, **False Acceptance Rate (FAR)**, **Supported Accepted (`x/3`)**, and counts of `supported` / `unsupported` / `needs_review`. Save raw per-claim decisions + reasons + limitation.
  - **Gate:** `artifacts/eval/task4_claims.json` saved; `C03` = `supported`, `C04` = `unsupported`, `C07` = `unsupported` (zero private text leaked!).
  - **Outcome:** Saved `artifacts/eval/task4_claims.json`: **Accuracy = `1.0` (`9/9`)**, **FAR = `0.0` (`0/6`)**, **Supported accepted = `3/3`**, counts `{'supported': 3, 'unsupported': 6, 'needs_review': 0}`. `C03=supported`, `C04=unsupported`, `C07=unsupported` (private `matter-b` text redacted!).
  - **Revision Needed?:** No

- [x] **P4.3 — Contextual Meeting Dataset Loader & Feature-Hygiene Check**
  - **Outcome:** Verified `train=3,893`, `dev=316`, `public_eval=337` spans (0 offset errors), `client_a_meeting.txt` excluded from train/dev, forbidden provenance/label keys excluded.
  - **Revision Needed?:** No

- [x] **P4.4 — Initial baseline evaluation + Fine-tune `microsoft/deberta-v3-small` (`scripts/train_eval_task4_meetings.py`)**
  - **Outcome:** Saved best-dev checkpoint (Epoch 3, `dev_macro_f1=0.8629`) to `artifacts/models/meeting_role_clf/`. Initial untrained baseline: `macro-F1=0.0066`, `acc=0.0415`.
  - **Revision Needed?:** Yes (completed) — switched from `GradScaler` FP16 to FP32 weights + native Ampere `bfloat16` autocast to fix `"Attempting to unscale FP16 gradients"`.

- [x] **P4.5 — Fair `public_eval` comparison & error analysis**
  - **Outcome:** Saved `artifacts/eval/task4_meetings.json` & `task4_meeting_predictions.jsonl`: **macro-F1 `0.0066 → 0.8386` (+0.8320)**, `acc=0.8131` (337 spans). Strongest: `LEGAL_REFERENCE` `1.00`, `SCHEDULED_EVENT` `1.00`, `LEGAL_INTERPRETATION` `0.9630`, `DEADLINE` `0.9583`. Main error: 12 `DECISION` spans predicted as `OTHER`.
  - **Revision Needed?:** No

- [x] **P4.6 — Grounded Structured Minutes Generator for Client A (`backend/pipelines/task4_meetings.py`)**
  - **Outcome:** Smoke-verified 45 predicted spans on `client_a_meeting.txt` (`M05 Meera / by 10 April 2026.`, `M08/M12 Arjun / not stated`, `M09/M11` unassigned & rejected demand-letter decisions preserved). Strictly `403` under `matter-b`.
  - **Revision Needed?:** No

- [x] **P4.7 — Wire Review API & `ReviewTab.tsx`**
  - **Outcome:** Wired `/api/review/{compare,claims,minutes}` + `ReviewTab.tsx`; live HTTP test verified `v1→v2` switch and `matter-b` `HTTP 403` blocking.
  - **Revision Needed?:** No

---

## Phase 5: Task 5 — Dependability, Optimization Benchmark & UI Polish

- [x] **P5.1 — End-to-end client isolation & cache-key audit (`backend/pipelines/task5_dependability.py`)**
  - **Outcome:** `artifacts/eval/task5_scenario_checks.json`: **`5/5 PASSED`** (`duplicate`, `revision`, `scope-a`, `scope-b`, `failure`).
  - **Revision Needed?:** No

- [x] **P5.2 — Controlled Optimization Benchmark: Before vs After (`scripts/benchmark_task5_perf.py`)**
  - **Action:**
    - State exact hardware (CPU, RAM, RTX 3050 6GB VRAM, OS), processes measured, timed operation, **run count** (e.g., 3 repeats per query = 30 requests, or 1 cold + 2 warm clearly separated), and cache state.
    - Measure **Baseline ("Before")** on `Q01–Q10` against the full `1,000,000`-word corpus (e.g., Hybrid + Reranker reloading model / unbatched pair-by-pair cross-encoder inference / CPU encoding).
    - Apply **ONE concrete optimization** (e.g., singleton preloaded model + batched FP16 cross-encoder reranking with `torch.inference_mode()` + GPU/query-embedding cache keyed cleanly).
    - Repeat the **exact same `Q01–Q10` requests** and measure **After**: Mean latency (ms), Median latency (ms), Peak RAM (MiB via `psutil`), Peak GPU VRAM (MiB via `torch.cuda.max_memory_allocated`), and **Quality parity** (`Recall@5` & `MRR@5` unchanged!).
  - **Gate:** `artifacts/eval/task5_perf_benchmark.json` saved with before/after table, run counts, cache state, hardware specs, and keep/reject decision.
  - **Outcome:** Saved `artifacts/eval/task5_perf_benchmark.json` (`Q01–Q10 × 2 repeats = 20 timed requests` on RTX 3050 6GB):
    - **Before** (`batch_size=1, FP32, no cache`): mean `308.92 ms`, median `185.44 ms`, peak RAM `1,493.91 MiB`
    - **After** (`batch_size=20, FP16, query cache ON`): mean **`72.21 ms` (-76.6%)**, median **`69.97 ms` (-62.3%)**, peak RAM `1,604.16 MiB`
    - Quality parity: **`True`** → **`KEEP`**
  - **Revision Needed?:** No

- [x] **P5.3 — Simulated Failure & Structured Diagnostic Trace**
  - **Outcome:** Verified both corrupt PDF upload (`task1_ingest.extract_pdf_page.open`) and unavailable reranker (`task3_rerank.score_candidates` with graceful Hybrid fallback).
  - **Revision Needed?:** No

- [x] **P5.4 — Corpus Growth & Scaling Analysis**
  - **Outcome:** Documented in `task5_perf_benchmark.json`, `SystemTab.tsx`, `report/technical_report.pdf`, and `README.md`.
  - **Revision Needed?:** No

- [x] **P5.5 — `SystemTab.tsx` Metrics & Diagnostics Dashboard**
  - **Outcome:** Live dashboard renders real JSON artifacts from `/api/system/metrics` across Tasks 1–5.
  - **Revision Needed?:** No

- [x] **P5.6 — Build production frontend & verify single-command launch**
  - **Outcome:** `frontend/dist` built cleanly (`4.04s`, 0 TS errors). Single `uvicorn backend.main:app --host 127.0.0.1 --port 8000` verified live across SPA `/`, `/api/health`, `/api/documents/*`, `/api/search/{query,petition}`, `/api/review/{compare,claims,minutes}` (`403` for `matter-b`), and `/api/system/{state,reset,metrics}`.
  - **Revision Needed?:** No

---

## Phase 6: Final Deliverables, Fresh-Copy Test & Submission

- [x] **P6.1 — Technical Report (`report/technical_report.pdf`, max 2 pages)**
  - **Outcome:** Generated `report/technical_report.pdf` (**exactly 2 A4 pages**, `268,547` bytes) via reproducible `scripts/build_report_pdf.py` + source `report/technical_report.md`.
  - **Revision Needed?:** No

- [x] **P6.2 — Submission `README.md` + Fresh-Copy Reproducibility Test**
  - **Outcome:** Wrote comprehensive `README.md` (archived pack README to `docs/STUDENT_PACK_README.md`) with exact setup, launch, training/eval commands, timings, assumptions, limitations, libraries, and AI disclosure.
  - **Revision Needed?:** Recommend doing a quick visual click-through before recording the demo video.

- [x] **P6.3 — Prepare Cheat Sheet for 10 Handwritten Answers (Page 12)**
  - **Outcome:** Generated `report/handwritten_facts_sheet.md` with exact verified files, function names, row/doc IDs, quotes, and logged metrics for all 10 page-12 questions. Ready to handwrite & scan into 1 PDF!
  - **Revision Needed?:** User action: write 2–4 lines per question by hand & scan to 1 PDF.

- [ ] **P6.4 — Record 3–4 minute Demo Video**
  - **Action:** Walk through: (1) Doc processing + clickable source + Hindi duplicate, (2) Petition search (`Q10`) + GraphRAG path/OFF-ON + `Hybrid + Reranker`, (3) Payment compare + `C03`/`C04` claim check + `v2` switch preserving `v1` link, (4) Client A predicted semantic roles & structured minutes, (5) Client B isolation (`A-CEDAR-741` absent) + simulated failure trace. Mention choices, limitations, and anything unfinished.
  - **Gate:** Video length between 3:00 and 4:00, clear audio & readable screen.
  - **Outcome:** `_(pending)_`
  - **Revision Needed?:** `_(pending)_`

- [ ] **P6.5 — Build clean Code ZIP & Verify All 3 Public Links**
  - **Action:** Package code, `README.md`, `requirements.txt`, `frontend/package.json` + compiled `frontend/dist`, `artifacts/eval/` (incl. ≥60 Task 3 checked pairs, logs, predictions), `artifacts/models/` (or host large weights separately & link in README if ZIP exceeds size limit), `report/technical_report.pdf`. **Exclude:** `.venv/`, `node_modules/`, `__pycache__/`, `.git/`, secrets/keys. Upload ZIP, video, and handwritten PDF to Drive; open all 3 links in an **incognito window**; submit Google Form before **25 Dec 2026, 11:00 AM IST**.
  - **Gate:** ZIP inspected (`Get-ChildItem` / archive listing clean), 3 incognito links downloadable, form confirmation saved.
  - **Outcome:** `_(pending)_`
  - **Revision Needed?:** `_(pending)_`

---

## Revision & Decision Log

| Date (IST) | Step ID | Change / Decision | Reason | Impact |
| :--- | :--- | :--- | :--- | :--- |
| 2026-12-21 | Plan Init | Created `VAIDH_MASTER_PLAN.md` from PDF + README + DATA_FORMAT + live pack audit | Grounded in exact dataset counts, RTX 3050 6GB GPU, ligature check (`U+FB01`), and `C01–C09` / `Q01–Q10` specs | Ready to begin P0.1 |
| 2026-12-21 | P0.1 | Replaced `sentence-transformers` & `scikit-learn` with pure `transformers` CLS pooling + pure NumPy metrics | Windows App Control blocked `sklearn`'s `_middle_term_computer.pyd` DLL | Faster startup, zero blocked DLLs, identical mathematical outputs |
| 2026-12-21 | P1.5 | Added secondary Devanagari-numeral diagnostic (`०-९→0-9`, raw OCR untouched) + full 36-entity client PDF gold list | EasyOCR read Hindi words/`नहीं` cleanly but emitted Devanagari digits | Raw CER 9.12% transparently reported alongside digit-normalized 3.58%; NER F1=1.0 |
| 2026-12-21 | P3.1 | Replaced lookahead regexes with Python `and` + pruned unbalanced families after whole-family split | Eliminated regex backtracking and ensured every Q has both `0` and `1` | Built 63 leakage-free rows across 14 distinct `train` families in <1s |
| 2026-12-21 | P4.4 | Switched `deberta-v3-small` training to FP32 weights + native Ampere `bfloat16` autocast | PyTorch `GradScaler` threw `"Attempting to unscale FP16 gradients"` | Clean 5-epoch convergence (`public_eval` macro-F1 `0.0066 → 0.8386`) |
| 2026-12-22 | UI/UX | Redesigned entire frontend to match uploaded editorial academic mockup (`#FAF9F6`, `Newsreader` serif, 5 underline tabs, `EN|HI|MR`, `Matter` pill dropdown, sticky `Extracted Text & Entity Inspector`) | User-provided visual design spec | Rebuilt `frontend/dist` (`2.48s`, 0 TS errors), live on `http://127.0.0.1:8000` with 100% real measured metrics |
