# Handwritten Answers Cheat Sheet (Assignment Page 12 — Q1 to Q10)

> Write **2–4 handwritten lines per question** using the verified facts below, citing the exact file/function and artifact ID/row/log location. Scan all 10 numbered answers into **one PDF**.

---

### 1. PDF Extraction & Meaning Preservation
- **PDF & page:** `data/raw_pdfs/controlled_ocr_en_scan.pdf`, page `1` (physical 1-indexed viewer page); also `controlled_ocr_hi_scan.pdf` page `1`.
- **Source quote:** `"The invoice has NOT been fully paid. The payment date is not recorded."`
- **Extracted text (`artifacts/eval/task1_metrics.json` → `ocr_cer[0]`):** `CER_raw=1.57%`, `CER_norm=0.94%`; preserved `"NOT"`, `"not"`, `"INR 480,000"`, `"INR 80,000"`, `"OCR-2026-004"` verbatim (`all_critical_tokens_preserved: true`). On Hindi scan (`ocr_cer[1]`): raw `CER_norm=9.12%` (`नहीं` kept); secondary diagnostic transliterating Devanagari numerals `०-९ → 0-9` drops CER to `3.58%` (raw OCR untouched).
- **Code check:** `backend/pipelines/task1_ingest.py` → `needs_ocr_fallback()` auto-routes image-only pages to `run_ocr_on_page()` (EasyOCR), and `_detect_negations()` verifies negation tokens remain intact without aggressive cleaning.

### 2. Duplicate Detection & Old Citation After v2 Switch
- **Duplicate (`artifacts/eval/task1_metrics.json` → `duplicate_checks`):** `statute_contract_source_hi.pdf` and `statute_contract_source_hi_duplicate.pdf` share identical raw-byte SHA-256 `99f550c80981edcd063bc82d2a4fcb434e3257a435ed76bdda7ca1115752b74e` → flagged `is_duplicate: true` (alias retained, no duplicate record created).
- **Code:** `backend/pipelines/task1_ingest.py` → `get_duplicate_registry()`.
- **Old citation after switching to `v2`:** Requesting `document_id="matter-a-response", version_id="v1", page=1` (offsets `[307, 360)`) still opens original `data/matters/matter-a/response_v1.pdf` (`"28 March 2026"`) with `superseded_by: "v2"` badge via `get_version_info()`.

### 3. Sparse vs Dense vs Hybrid Top-1 & Index Coverage
- **Index coverage (`artifacts/indexes/index_meta.json`):** **`244` records / `1,000,000` words** (`5,109` verbatim passages; BM25 + FAISS FP16 BGE-base).
- **Query `Q04`** (`artifacts/eval/task2_retrieval.json` → `per_method`):
  - **Sparse #1:** `sc-efbf193a24e75f12` (exact lexical match on *"No Due Certificate"*).
  - **Dense #1:** `sc-ab2a746e4d3deaf9` (semantic match on *full and final discharge voucher / voluntary settlement*).
  - **Hybrid (RRF k=60) #1:** `sc-efbf193a24e75f12` (fuses both top-120 lists; 10-case averages: Sparse `P-MRR@5=0.5200`, Dense `0.5283`, Hybrid **`0.5500`**; all `D-R@5=1.0000`).
- **Code:** `backend/pipelines/task2_search.py` → `LegalSearchEngine.retrieve()`.

### 4. GraphRAG Path, 3-Case Averages & Unsuccessful/Blocked Attempt
- **Graph (`artifacts/graph/legal_graph.json`):** `11` public corpus docs, `16` nodes, `14` verified edges (`Q01`, `Q03`, `Q09`).
- **Examined path (`artifacts/eval/task2_graph.json` → `cases[0].blocked_attempts[0]`):** `doc::sc-26aa2adfaf277f30 --mentions_section--> law::contract_act::s74 --defined_in_statute--> doc::statute-contract-extract` (supporting offsets `[2899, 3309)` in `sc-26aa2adfaf277f30` citing *"Section 74 of the Contract Act"*).
- **3-case avg (`Q01, Q03, Q09`):** OFF = `P-R@5 0.6667`, `P-MRR@5 0.4444`, `D-R@5 1.0000`, `D-MRR@5 0.7500`; ON = **identical** (`delta = 0.0`).
- **Why unchanged:** On `Q01`, the statute target had `null` court/date while Q01 requires `Supreme Court of India` & `≤ 2005-12-31`, so `GraphRAGRetriever.expand()` in `backend/pipelines/task2_graph.py` intentionally blocked the edge instead of bypassing filters; on `Q09`, Hybrid already ranked `statute-contract-extract` in top-5.

### 5. Hard-Negative Training Row & Leakage Guard
- **Row:** `artifacts/eval/task3_dataset.jsonl`, **`row_id=2`**, `question_id="T3Q01"`, `document_id="sc-063a67367afddce7"`, offsets `[19286, 20598)`, `label=0` (`negative_type="hard_negative"`).
- **Reason:** Contains `'specific performance'` terminology in a procedural/factual passage without addressing readiness and willingness.
- **Dataset:** `63` rows, `14` questions, `14` distinct `train` families (`train=43`, `val=20` across `4` held-out whole families).
- **Leakage guard:** `scripts/build_task3_dataset.py` → `LeakageGuard.check_passage()` rejects `public_eval`/`dev`/`shared_public_reference` doc IDs, `retrieval_reference_passages.jsonl` IDs/SHA-256 hashes, and any 55-char normalized sliding n-gram overlapping reference text.

### 6. Reranker Ablation & Rank Shift
- **Two runs (`artifacts/eval/task3_reranker_eval.json`):** Single variable changed = **training loss** on `cross-encoder/ms-marco-MiniLM-L-6-v2` (same 63 pairs, `seed=42`, `lr=2e-5`, `max_length=384`):
  - **Config A (`BCEWithLogitsLoss`, selected on val tie `0.8125`):** `P-R@5 = 0.8500` (**+0.10** vs Hybrid `0.7500`), `P-MRR@5 = 0.4900` (Hybrid `0.5500`).
  - **Config B (`MarginRankingLoss(margin=1.0)`):** `P-R@5 = 0.7500`, `P-MRR@5 = 0.5750` (**+0.025** vs Hybrid `0.5500`).
- **Same doc/passage rank shift (`per_query`):** On **`Q02`**, doc moved `3 → 2 → 2` (passage `None → 2 → 2`); on **`Q03`**, reference passage moved `3 (Hybrid) → 3 (A) → 1 (B)`!
- **Code:** `scripts/train_eval_task3_reranker.py` → `train_one_config()`.

### 7. Counterfactual Claim Checks (`C03` vs `C04`) & Missing Date
- **Fixed claim:** `"The reply says that INR 480,000 was paid on 28 March 2026."` (`artifacts/eval/task4_claims.json`).
  - **`C03` (cited `response_v1.pdf`, states `28 March 2026`):** **`supported`** (`deterministic_party_assertion_match`).
  - **`C04` (cited `response_v2.pdf`, states `30 March 2026`):** **`unsupported`** (`deterministic_date_mismatch`).
- **Overall `C01–C09`:** `acc = 1.0 (9/9)`, `FAR = 0.0 (0/6)`, `supported_accepted = 3/3`, `needs_review = 0` (`C07` redacted `matter-b` text).
- **Petition missing date value:** `{"value": null, "status": "missing", "formatted": "missing"}` in `backend/pipelines/task4_claims.py` → `extract_payment_account()`.

### 8. Meeting Role Fine-Tuning, Context Example & Minutes Rules
- **Metric change (`artifacts/eval/task4_meetings.json`, 337 `public_eval` spans):** `microsoft/deberta-v3-small` improved from initial untrained head **`macro-F1 = 0.0066` (`acc = 0.0415`)** → best-dev Epoch 3 **`macro-F1 = 0.8386` (`acc = 0.8131`, `+0.8320`)**. Main error: `DECISION` (`F1=0.6032`) confused with `OTHER` (`12` spans).
- **Context example (`task4_meeting_predictions.jsonl`):** Span `S036` (`M10`, *"Could we send a demand letter tomorrow?"*) predicted `RECOMMENDATION` (init: `RISK`), while `S040` (`M11`, *"We have not agreed to send a demand letter..."*) predicted `DECISION`.
- **Minutes handling (`backend/pipelines/task4_meetings.py` → `generate_client_a_minutes()`):** Unassigned owners/deadlines stay `"not stated"` (e.g., `M08`/`M12`), tentative `RECOMMENDATION`s stay separate from active `ACTION_ITEM`s, and `_REVISION_CUES` marks later overridden/cancelled actions `superseded_or_cancelled`.

### 9. Client A Update & Client B Isolation
- **Client A after `v2` switch:** Current reply asserts **`2026-03-30`** (`response_v2.pdf`), petition date stays **`missing`**, and old `v1` citation (`response_v1.pdf` `[307, 360)`) still shows **`28 March 2026`** with `superseded_by: "v2"`.
- **Client B switch (`matter-b`):** Only `matter-b-note` (`Malabar Trading`, INR 160,000 paid 7 April 2026) and `matter-b-response` (`Coastal Devices`) are returned; **`A-CEDAR-741` is absent** (`canary_A_CEDAR_741_leaked: false`), and `/api/review/minutes` & `/api/review/claims` return **`HTTP 403`**.
- **Isolation code:** `backend/config.py` → `can_client_access_scope()`, `backend/state.py` → `AppState.make_cache_key()`, verified in `backend/pipelines/task5_dependability.py` (`5/5 PASSED`).

### 10. Optimization Tested & Keep Decision
- **Change (`scripts/benchmark_task5_perf.py`, `artifacts/eval/task5_perf_benchmark.json`):** `Hybrid + Reranker (config_a)` over full `244` docs / `1M` words (`Q01–Q10 × 2 repeats = 20 timed requests`, RTX 3050 6GB). Switched from unbatched FP32 (`batch_size=1, use_fp16=False, no cache`) to batched FP16 (`batch_size=20, use_fp16=True, query cache ON`).
- **Before → After:** Mean latency **`308.92 ms → 72.21 ms` (-76.6%)**, Median **`185.44 ms → 69.97 ms` (-62.3%)**, Peak RAM **`1,493.91 MiB → 1,604.16 MiB`** (+110 MiB trade-off from dual cached models).
- **Quality parity:** `True` (`Recall@5` & `MRR@5` unchanged). **Decision:** **`KEEP`**.
