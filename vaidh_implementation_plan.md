# Vaidh — Applied AI Developer Assignment Implementation Plan

> **Purpose:** Master execution blueprint for building **Vaidh** (IIT Kanpur Exploration Lab — Applied AI Developer Assignment) using **Python (FastAPI)** + **React (Vite + TypeScript + Tailwind CSS)**.
> **Deadline:** 25 December 2026, 11:00 AM IST.
> **Core Principle:** Every extracted entity, search answer, graph edge, claim check, and meeting minute **must** link back to its exact source (PDF page, corpus character offset, or transcript span). Never hallucinate—explicitly state when the supplied text is insufficient.

---

## 1. Strict Assignment Guardrails (Non-Negotiable)

1. **100% Local Execution:** No paid APIs, no external SaaS calls, no login/auth required.
2. **Data Hygiene & No Leakage:**
   - Task 2's 10 evaluation cases (`Q01–Q10`) and `retrieval_reference_passages.jsonl` are **evaluation only**—never include them (or their quoted text) in Task 3 training/validation.
   - `data/meetings/client_a_meeting.txt` is in `public_eval.jsonl`—never train on it, and keep it **private to Client A**.
   - Never hardcode Client A's amounts/dates or read `data/references/review_example.json` / `claim_checks.jsonl` expected labels as app inputs; use reference files strictly for evaluation scoring.
3. **Client Isolation:** Public legal corpus is shared; `matter-a` and `matter-b` files, meeting transcripts, generated minutes, and cached outputs must never leak across clients (Client B must never see Client A's text or `A-CEDAR-741`).
4. **Two Required Trained Models:**
   - **Model 1 (Task 3):** Passage Reranker + 1 controlled ablation.
   - **Model 2 (Task 4):** Contextual 12-class Semantic Role Classifier for legal meetings.
5. **Single-Command Reviewer Launch:** Build React into `frontend/dist` and serve it via FastAPI so reviewers only need one `uvicorn` command. Never include `node_modules/` or `.venv/` in the final ZIP.

---

## 2. Target Repository Structure

```text
vaidh/
├── data/                          # Supplied IITK student pack (do not modify raw files)
├── artifacts/                     # Generated indexes, trained checkpoints, eval logs, predictions
│   ├── indexes/                   # BM25 index, FAISS dense index, passage metadata JSONL
│   ├── graph/                     # NetworkX GraphRAG JSON (10-15 public corpus docs)
│   ├── models/
│   │   ├── reranker_cfg_a/        # Frozen Task 3 reranker (Config A)
│   │   ├── reranker_cfg_b/        # Frozen Task 3 reranker (Config B - ablation)
│   │   └── meeting_role_clf/      # Fine-tuned Task 4 12-class classifier
│   └── eval/                      # All JSON/CSV metric tables, predictions, timing logs
├── backend/
│   ├── main.py                    # FastAPI app + static serving of frontend/dist
│   ├── config.py                  # Paths, client matter boundaries, active version state
│   ├── pipelines/
│   │   ├── task1_ingest.py        # Native PDF + OCR fallback, CER, NER, SHA-256 dedup, chunking
│   │   ├── task2_search.py        # BM25, Dense (FAISS), RRF Hybrid, metadata filters, grounded QA
│   │   ├── task2_graph.py         # NetworkX GraphRAG (10-15 docs) + path provenance
│   │   ├── task3_rerank.py        # Dataset checks, cross-encoder training, ablation, inference
│   │   ├── task4_claims.py        # Dynamic payment comparison + 2-stage NLI/rule claim verifier
│   │   ├── task4_meetings.py      # Context-window role classifier training/eval + minutes generator
│   │   └── task5_dependability.py # Client isolation checks, latency/RAM benchmark, failure simulation
│   └── routers/
│       ├── documents.py           # /api/documents/*
│       ├── search.py              # /api/search/*
│       ├── review.py              # /api/review/*
│       └── system.py              # /api/system/*
├── scripts/                       # Standalone reproducible CLI scripts for training & evaluation
│   ├── build_indexes.py
│   ├── eval_task1_ocr_ner.py
│   ├── eval_task2_retrieval.py
│   ├── eval_task2_graph.py
│   ├── train_eval_task3_reranker.py
│   ├── eval_task4_claims.py
│   ├── train_eval_task4_meetings.py
│   └── benchmark_task5_perf.py
├── frontend/                      # React + Vite + TypeScript + Tailwind CSS
│   ├── package.json
│   └── src/
│       ├── App.tsx                # Top bar (Client Switcher + v1/v2 Reply Selector) + Tabs + Split Pane
│       ├── components/
│       │   ├── SourceInspector.tsx # Persistent right-hand source viewer (PDF page / corpus offset / transcript)
│       │   ├── DocumentsTab.tsx   # Task 1: Upload, OCR/Native diff, NER highlights, duplicate & version log
│       │   ├── SearchTab.tsx      # Task 2 & 3: Typed/Petition QA, Sparse/Dense/Hybrid, Graph toggle, Reranker toggle
│       │   ├── ReviewTab.tsx      # Task 4: Payment comparison, C01-C09 claim checks, Client A minutes
│       │   └── SystemTab.tsx      # Task 5: Metrics dashboards, latency/RAM table, failure simulation
│       └── api/client.ts          # Typed fetch wrappers for FastAPI
├── report/
│   └── technical_report.pdf       # Max 2 pages
├── requirements.txt
└── README.md                      # Exact setup, build, training, eval, and reset commands
```

---

## 3. Phased Execution Plan

### Phase 0: Environment & Data Audit (2–3 Hours)
- **Actions:**
  1. Inspect `data/required_inputs.json`, `data/scenario_checks.json`, `data/clean_corpus/splits.jsonl`, `data/evaluation/retrieval_queries.jsonl`, `data/references/claim_checks.jsonl`, and `data/meetings/label_schema.json`.
  2. Set up Python virtual environment (`fastapi`, `uvicorn`, `pymupdf`, `pdfplumber`, `paddleocr` or `pytesseract`, `rank-bm25`/`bm25s`, `faiss-cpu`, `sentence-transformers`, `transformers`, `torch`, `networkx`, `scikit-learn`, `psutil`).
  3. Scaffold `frontend/` with Vite (`react-ts`) + Tailwind CSS and configure Vite proxy to `http://127.0.0.1:8000`.
- **Verification:** FastAPI `/api/health` returns `200 OK` and React dev server renders the shell.

---

### Phase 1: Task 1 — Document Ingestion, OCR, NER, Versioning & Chunking
- **Exact Inputs (`data/required_inputs.json`):**
  - Public PDFs (`data/raw_pdfs/`): `statute-contract_source_en.pdf` (page 31), `statute_contract_source_hi.pdf` (page 2), `controlled_ocr_en_scan.pdf` (page 1), `controlled_ocr_hi_scan.pdf` (page 1). Use 1-indexed PDF viewer page numbers.
  - All 5 one-page client PDFs under `data/matters/matter-a/` and `data/matters/matter-b/`.
- **Implementation:**
  1. **Extraction + OCR Fallback:** Extract native text with `PyMuPDF` (`fitz`). Run a corruption/empty-text heuristic (e.g., too few printable chars, high replacement/garbage ratio, or scanned image page) to automatically switch to OCR (`PaddleOCR` or `Tesseract` with `eng+hin`). Preserve amounts, dates, and `"not"`.
  2. **NER + Source Offsets:** Hybrid extractor—high-precision regex for `INR`/currency amounts, dates, and statutory sections (`Section 74`, `Contract Act`) + lightweight NER for persons/organizations. Store `(text, label, doc_id, page_num, start_char, end_char)`.
  3. **Duplicate & Version Tracking:**
     - Compute SHA-256 of normalized text to flag the Hindi duplicate uploaded under a different filename.
     - Maintain immutable document version records (`response_v1.pdf` vs `response_v2.pdf`). Switching Client A's active reply to `v2` must keep old `v1` citations resolvable to `v1` while displaying a badge: *"Newer version available (`response_v2.pdf`)"*.
  4. **Corpus Chunking:** Chunk `data/clean_corpus/documents.jsonl` (all **244 records / 1M words**, without recleaning) into sentence-aware overlapping passages (~250 words, 40-word overlap) preserving `document_id`, `start_char`, `end_char`, and metadata (`court`, `date`, `document_type`).
  5. **Evaluation:** Compute **CER** on the two synthetic scans against their supplied reference text (and/or NER Precision/Recall/F1 on a checked entity list). Save results to `artifacts/eval/task1_metrics.json`.

---

### Phase 2: Task 2 — Legal Library Search (Part 1) & GraphRAG (Part 2)
- **Part 1: Sparse, Dense & Hybrid Search**
  1. **Indexes:** Build Sparse (`BM25`) and Dense (`BAAI/bge-base-en-v1.5` + `FAISS`) indexes over all 244 records / 1M words. Display indexed record count (`244`) and word count (`~1,000,000`) in the UI.
  2. **Hybrid Fusion:** Combine Sparse and Dense top-K lists using **Reciprocal Rank Fusion (RRF)**: $\text{score}(d) = \sum \frac{1}{k + \text{rank}(d)}$ ($k=60$).
  3. **Metadata Filters:** Respect each query's `court`, `date`, and `document_type` filters (`null` = no filter). Ensure missing metadata does not silently drop valid statutes when filters are `null` (e.g., `Q09`).
  4. **Petition-Derived Query (`Q10`):** Dynamically extract the core legal issue from Client A's `petition.pdf` to auto-populate a search query (keep the wording fixed across Sparse/Dense/Hybrid evaluation).
  5. **Grounded Answer Generation:** Produce a 3–5 sentence extractive/grounded answer from top passages, citing `[doc_id:passage_id]` for every claim, explicitly surfacing opposing evidence, and stating when sources are insufficient.
  6. **Evaluation:** Run `Q01–Q10` through Sparse, Dense, and Hybrid. Fix and document the passage-overlap matching rule before scoring. Save **Recall@5** and **MRR@5** table to `artifacts/eval/task2_retrieval.json`.
- **Part 2: Small Controlled GraphRAG**
  1. Select **10–15 public corpus records** (judgments + statutory extracts) covering 3 test cases including **`Q09`**. Record their exact `document_id`s.
  2. Build a `NetworkX` directed graph with supported edges (`Judgment --cites--> LawSection`, `LawSection --in_statute--> StatuteExtract`, `Judgment --cites_case--> Judgment`). Store the exact supporting passage text and offsets on every edge.
  3. At query time (when GraphRAG is enabled), traverse 1–2 hops from top retrieved nodes to pull linked statutory/case passages, enforcing the same client and metadata filters.
  4. Evaluate Graph **OFF vs. ON** on the 3 chosen cases (including `Q09`) keeping all other settings fixed. Log examined paths, supporting passages, and metric deltas to `artifacts/eval/task2_graph.json`.

---

### Phase 3: Task 3 — Train Passage Reranker + Controlled Ablation
- **Dataset Creation (`artifacts/eval/task3_dataset.jsonl`):**
  1. Select `train` records from `data/clean_corpus/splits.jsonl`. Write an automated **leakage guard** verifying zero overlap with `Q01–Q10` queries, reference passages, or evaluation case IDs.
  2. Curate **$\ge 60$ verified `(question_id, question, passage, document_id, start_char, end_char, label, reason)` rows** across $\ge 10$ distinct questions and $\ge 5$ train case families.
  3. Include **hard negatives** (`label=0`): passages sharing keywords/entities with the question but addressing a different legal issue.
  4. Hold out **whole case families** for validation ($\ge 3$ distinct questions from $\ge 2$ families, each with both `1` and `0` passages).
- **Training & Ablation (`scripts/train_eval_task3_reranker.py`):**
  1. Base model: `cross-encoder/ms-marco-MiniLM-L-6-v2` (fast on CPU/GPU, strong legal ranking baseline).
  2. **Controlled Ablation (change exactly 1 variable):**
     - *Config A:* Trained with hard negatives + BCE loss.
     - *Config B:* Trained with random negatives (or margin/ranking loss) — same epochs, learning rate, seed, and data size.
  3. Select the preferred configuration strictly using **validation MRR@5** (never public eval scores).
  4. Retrain both configs on all training pairs with their chosen hyperparameters, freeze checkpoints (`artifacts/models/reranker_cfg_a`, `reranker_cfg_b`), and rerank the **same top-20 Hybrid candidate pool** on `Q01–Q10`.
  5. Log per-question and 10-question average **Recall@5** and **MRR@5** for: `Hybrid`, `Hybrid + Reranker A`, and `Hybrid + Reranker B`.

---

### Phase 4: Task 4 — Client Evidence Comparison, Claim Checker & Meeting Classifier
- **Part 1: Payment Comparison & Claim Verification**
  1. **Dynamic Comparison:** Parse Client A's `petition.pdf` and active reply (`response_v1.pdf` or `response_v2.pdf`) dynamically to extract:
     - Payment status (`partially paid` vs `fully paid`)
     - Amount (`INR 80,000` vs `INR 480,000`)
     - Payment date (`missing` for petition — never borrow invoice/due/reply dates; `28 March 2026` for `v1`; `30 March 2026` for `v2`).
     - Flag disagreements and link every cell to its exact source sentence + page.
  2. **Claim Checker (`C01–C09`):**
     - Implement a **two-stage verifier**:
       1. *Deterministic checks:* Client-isolation permission check + exact amount/date/negation consistency check against the cited passage.
       2. *Semantic NLI:* Local pretrained NLI model (`MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`) to classify `supported`, `unsupported`, or `needs review` with a human-readable reason.
     - Verify counterfactual `C03` (28 March claim vs `v1` -> `supported`) vs `C04` (28 March claim vs `v2` -> `unsupported`).
     - Score all 9 rows in `data/references/claim_checks.jsonl` (mapping `supported_as_party_assertion` -> `supported`, others -> `unsupported`). Report **Accuracy** and **False Acceptance Rate** + decision counts.
- **Part 2: Legal Meeting Semantic Role Classifier (Model #2)**
  1. Load `train.jsonl` (80 meetings), `dev.jsonl` (10 meetings), and `public_eval.jsonl` (10 meetings) from `data/meetings/`, resolving `source_file` relative to the student-pack root.
  2. **Context Strategy:** Format each supplied span with its surrounding transcript window:
     `[PREV_CONTEXT] <prev 1-2 turns> [TARGET] <span_text> [NEXT_CONTEXT] <next 1-2 turns>`.
  3. **Model & Training:** Fine-tune `microsoft/deberta-v3-small` (12-class classification head). Tune hyperparameters strictly on `dev.jsonl`.
  4. **Fair Evaluation:** Evaluate both the **initial model** (untrained 12-label head, same architecture/context) and the **fine-tuned model** on `public_eval.jsonl` using **Macro-F1** and per-class Precision, Recall, F1, and support counts. Save logs and predictions to `artifacts/eval/task4_meetings.json`.
  5. **Structured Minutes for Client A:** Run the fine-tuned model on `data/meetings/client_a_meeting.txt` and group predicted spans into structured minutes (Facts, Decisions, Required Documents, Pending Actions, Risks, Dates/Deadlines). Rules:
     - Assign owner/deadline **only when explicitly stated**; otherwise output `"not stated"`.
     - Detect later-turn revisions/cancellations so tentative suggestions or cancelled items do not become active actions.
     - Link every minute item to its exact transcript span.

---

### Phase 5: Task 5 — Dependability, Optimization & React UI Polish
- **Client Separation:** Enforce `active_client` (`matter-a` | `matter-b`) at the FastAPI dependency layer and include `(client_id, active_reply_version)` in all cache keys. Verify Client B's invoice query excludes all Client A text, `A-CEDAR-741`, transcript, and minutes.
- **Optimization Benchmark:**
  - Pick one measurable bottleneck (e.g., dense query encoding + FAISS search with preloaded/cached embeddings, or batched FP16 cross-encoder reranking).
  - Measure **Before vs. After** on `Q01–Q10` against the full 1M-word corpus: mean & median latency (ms), peak RAM (MiB via `psutil`), run count, cache state, and Recall@5/MRR@5 parity.
- **Failure Simulation:** Add a UI button/test case that uploads a deliberately corrupt PDF (or toggles a simulated unavailable model) and displays a clear user-facing error + structured diagnostic trace showing which pipeline step failed.
- **React UI Verification:**
  - Top bar: Client Switcher (`Matter A` / `Matter B`) + Active Reply Selector (`v1` / `v2`).
  - Persistent Right-Hand **Source Inspector**: Clicking any entity, search citation, graph edge, payment cell, or meeting minute highlights the exact source text/PDF page.
  - Build `frontend/dist` and verify single-command launch via `uvicorn backend.main:app`.

---

## 4. API Contract Summary (FastAPI <-> React)

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/api/system/state` | `GET / POST` | Get/set `active_client` (`matter-a`/`matter-b`) and `active_reply_version` (`v1`/`v2`). |
| `/api/documents/list` | `GET` | List public + active-client documents, version history, and duplicate flags. |
| `/api/documents/upload` | `POST` | Run native/OCR extraction, NER, and SHA-256 duplicate check (supports failure simulation). |
| `/api/documents/source` | `GET` | Fetch exact PDF page image/text or corpus/transcript passage by `(doc_id, version, page/offsets)`. |
| `/api/search/query` | `POST` | Run Sparse, Dense, Hybrid, Hybrid+Reranker, with optional GraphRAG and metadata filters. |
| `/api/search/petition` | `GET` | Auto-derive search question from Client A's `petition.pdf` and return grounded results. |
| `/api/review/compare` | `GET` | Dynamic side-by-side payment comparison for Client A (`petition` vs active `v1`/`v2` reply). |
| `/api/review/claims` | `GET / POST` | Run `C01–C09` claim verification and counterfactual `C03`/`C04` check. |
| `/api/review/minutes` | `GET` | Return predicted 12-class spans + structured minutes for Client A (403/hidden if Client B active). |
| `/api/system/metrics` | `GET` | Return all saved evaluation tables (Tasks 1–5) and before/after latency/RAM benchmarks. |

---

## 5. Final Submission Checklist (Before 25 Dec, 11:00 AM IST)

- [ ] **Code ZIP:** Code, `README.md` (tested on a fresh copy), `requirements.txt`, `frontend/package.json` + compiled `frontend/dist` (NO `node_modules/` or `.venv/`), `>=60` checked Task 3 pairs, checkpoints/repro scripts, eval logs/predictions, and **2-page max technical report**.
- [ ] **Demo Video (3–4 min):** Show (1) Doc processing + clickable source, (2) Petition search + GraphRAG + Hybrid+Reranker, (3) Payment comparison + C03/C04 claim check + v2 switch, (4) Client A meeting roles & minutes, (5) Client B isolation + simulated failure.
- [ ] **10 Handwritten Answers (1 PDF):** 2–4 handwritten lines per question from Page 12, citing exact file/function names, row/doc IDs, and logged numbers.
- [ ] **Link Check:** Open all 3 Google Drive links in an incognito browser window to confirm public view/download access.