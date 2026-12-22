"""Render report/technical_report.pdf (strictly <= 2 A4 pages) using PyMuPDF Story."""

from __future__ import annotations

from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "report" / "technical_report.pdf"

HTML = """
<style>
  body { font-family: Helvetica, Arial, sans-serif; font-size: 7.5pt; line-height: 1.28; color: #1e293b; }
  h1 { font-size: 13pt; color: #1e1b4b; margin: 0 0 2pt 0; }
  h2 { font-size: 8.8pt; color: #312e81; border-bottom: 0.7pt solid #cbd5e1; padding-bottom: 1pt; margin: 6.5pt 0 2.5pt 0; }
  p { margin: 2.2pt 0; }
  ul { margin: 1.5pt 0 2pt 12pt; padding: 0; }
  li { margin: 1pt 0; }
  table { border-collapse: collapse; width: 100%; margin: 2.8pt 0; font-size: 7.1pt; }
  th { background-color: #eef2ff; color: #1e1b4b; font-weight: bold; text-align: left; padding: 2pt 4pt; border: 0.5pt solid #cbd5e1; }
  td { padding: 1.8pt 4pt; border: 0.5pt solid #cbd5e1; }
  .meta { font-size: 7pt; color: #475569; margin-bottom: 4pt; }
  .note { font-size: 6.8pt; color: #475569; margin-top: 6pt; border-top: 0.5pt solid #e2e8f0; padding-top: 2.5pt; }
</style>
<h1>Vaidh &mdash; Technical Report</h1>
<p class="meta"><b>Applied AI Developer Assignment (Exploration Lab, IIT Kanpur)</b> &bull; Python 3.12 (FastAPI) + React/Vite/TS/Tailwind (single <code>uvicorn</code> command) &bull; NVIDIA RTX 3050 6GB Laptop GPU, CUDA 12.6, 100% local (no paid APIs/login)</p>

<h2>1. Architecture, Data Hygiene &amp; Guardrails</h2>
<p>Every extracted entity, search citation, graph edge, payment cell, claim verdict, and meeting minute links to its exact source (1-indexed physical PDF page, 0-based Unicode code-point corpus offset, or transcript span). <code>scripts/audit_data.py</code> verified <b>244 corpus records / exactly 1,000,000 words</b> (241 judgments = 995,065 words; 3 statutory extracts = 4,935 words), 10 retrieval queries / 11 references, 100 meetings / 4,546 spans, <b>0 offset errors</b>, and identical SHA-256 bytes on the Hindi duplicate PDF (<code>99f550c8...</code>). Strict isolation separates <code>matter-a</code> and <code>matter-b</code> across documents, <code>client_a_meeting.txt</code>, generated minutes, and <code>(client_id, reply_version)</code> cache keys. Zero-leakage guards keep Q01&ndash;Q10 and reference passages out of Task 3 training, and <code>client_a_meeting.txt</code> out of Task 4 train/dev. All 5 client PDFs contain <code>U+FB01/U+FB02</code> ligatures; NFKC normalization is applied only during matching while raw offsets stay intact for display. Because Windows App Control blocked <code>scikit-learn</code>'s <code>_middle_term_computer.pyd</code>, BGE embeddings use pure <code>transformers</code> CLS pooling + L2 norm and Task 4 metrics use pure NumPy.</p>

<h2>2. Task 1 &mdash; Ingestion, OCR Fallback, NER, Deduplication &amp; Chunking</h2>
<p>Only the 4 named public PDF pages and 5 one-page client PDFs were extracted (full statute PDFs retained for source inspection). <code>needs_ocr_fallback()</code> routes image-only/corrupted pages to EasyOCR (en/hi) while preserving amounts, dates, and negations.</p>
<ul>
  <li><b>OCR CER (<code>ocr_ground_truth.jsonl</code>):</b> <code>controlled-ocr-en</code> achieved <b>CER<sub>raw</sub>=1.57%</b>, <b>CER<sub>norm</sub>=0.94%</b> (all critical tokens preserved: <code>OCR-2026-004</code>, <code>INR 480,000</code>, <code>INR 80,000</code>, <code>NOT</code>, <code>not</code>). <code>controlled-ocr-hi</code> scored CER<sub>raw</sub>=9.42%, CER<sub>norm</sub>=9.12% (Hindi negation token preserved); a secondary diagnostic transliterating Devanagari numerals (0-9, raw output untouched) cuts CER to <b>3.58%</b> and restores <code>4,80,000</code> and <code>80,000</code> (remaining errors: digit 0 read as letter O in OCR-2O26, and <code>|</code>/<code>l</code> for danda).</li>
  <li><b>NER, Dedup &amp; Chunking:</b> Rule-based legal NER across all 5 client PDFs (n=36 entities) achieved <b>P=1.0, R=1.0, F1=1.0</b> (limitation: misses unseen arbitrary names). Legacy Devanagari font quirks were noted on <code>statute_contract_source_hi.pdf</code> p.2. SHA-256 flags the Hindi duplicate without duplicating records. Verbatim chunking produced <b>5,109 overlapping passages</b> (250 words, 40-word overlap) with 100% invariant-verified offsets.</li>
</ul>

<h2>3. Task 2 &mdash; Full-Corpus Legal Search &amp; Small Controlled GraphRAG</h2>
<p>Indexes cover all <b>244 records / 1,000,000 words</b>: BM25 (1.18s) and FAISS <code>IndexFlatIP</code> FP16 BGE (5,109&times;768, 42.6s on CUDA). Hybrid fuses top-120 lists via RRF (k=60). Null filters preserve missing-metadata records (critical for Q09). Q10 derives its fixed query dynamically from <code>petition.pdf</code>. Pre-declared matching rule: doc = exact <code>document_id</code> (dedup top-5); passage = same <code>document_id</code> + <code>text_sha256</code> + span overlap &ge; 0.30. Extractive answers produce 3&ndash;5 cited sentences including limiting/opposing evidence and abstain on insufficient overlap.</p>
<table>
  <tr><th>Method (Q01&ndash;Q10, full 1M words)</th><th>Passage R@5</th><th>Passage MRR@5</th><th>Doc R@5</th><th>Doc MRR@5</th></tr>
  <tr><td>Sparse (BM25)</td><td>0.8500</td><td>0.5200</td><td>1.0000</td><td><b>0.8833</b></td></tr>
  <tr><td>Dense (BGE-base + FAISS)</td><td><b>0.9000</b></td><td>0.5283</td><td>1.0000</td><td>0.8500</td></tr>
  <tr><td>Hybrid (RRF k=60)</td><td>0.7500</td><td><b>0.5500</b></td><td>1.0000</td><td>0.8583</td></tr>
</table>
<p><b>GraphRAG (Q01, Q03, Q09):</b> One NetworkX graph of <b>11 public corpus docs</b> (3 statutory extracts + 8 judgments), 16 nodes, and 14 edges with verbatim quotes &amp; offsets. Local Act context disambiguates section mentions. OFF vs ON tied (P-R@5=0.6667, P-MRR@5=0.4444, D-R@5=1.0000, D-MRR@5=0.7500). <b>Unsuccessful/blocked attempt:</b> On Q01, path <code>sc-26aa2adfaf277f30 &rarr; law::contract_act::s74 &rarr; statute-contract-extract</code> was intentionally blocked because the statute has <code>null</code> court/date while Q01 requires Supreme Court &amp; &le; 2005-12-31. On Q09, Hybrid already ranked the statute extract in top-5.</p>

<h2>4. Task 3 &mdash; Trained Passage Reranker &amp; Single-Variable Ablation</h2>
<p>Curated <b>63 checked pairs</b> across <b>14 distinct questions and 14 distinct <code>train</code> case families</b> (train=43/10 qs, val=20/4 held-out whole families), guarded against <code>public_eval</code>/<code>dev</code>/<code>shared_public_reference</code> doc IDs, SHA-256 hashes, and 55-char normalized sliding n-grams (zero thematic overlap with Q01/Q07). Base model: <code>cross-encoder/ms-marco-MiniLM-L-6-v2</code> (Nogueira &amp; Cho 2019, arXiv:1901.04085). <b>Single variable changed:</b> training loss &mdash; Config A: <code>BCEWithLogitsLoss</code> vs Config B: <code>MarginRankingLoss(margin=1.0)</code> (fixed seed=42, lr=2e-5, max_length=384). Both tied on held-out val (<b>val_MRR@5=0.8125</b>); <code>config_a</code> selected strictly on val tie-breaker (epoch 1). Both were retrained on all 63 pairs, frozen, and evaluated on the <b>exact same top-20 Hybrid pool</b> (zero reference injection):</p>
<table>
  <tr><th>Pipeline (Q01&ndash;Q10, same top-20 pool)</th><th>Passage R@5</th><th>Passage MRR@5</th><th>Doc R@5</th><th>Doc MRR@5</th></tr>
  <tr><td>Hybrid baseline</td><td>0.7500</td><td>0.5500</td><td>1.0000</td><td><b>0.8583</b></td></tr>
  <tr><td>Hybrid + Config A (BCE, val-selected)</td><td><b>0.8500</b> (+0.1000)</td><td>0.4900 (&minus;0.0600)</td><td>1.0000</td><td>0.8250</td></tr>
  <tr><td>Hybrid + Config B (MarginRankingLoss)</td><td>0.7500</td><td><b>0.5750</b> (+0.0250)</td><td>1.0000</td><td>0.8250</td></tr>
</table>
<p>Key shifts: on Q02, both rerankers lifted the exact reference passage from absent &rarr; #2; on Q03, Config B promoted it from #3 &rarr; #1. <b>Limit:</b> 63 pairs and a flat 4-question val split limit discrimination between losses; reordering top-20 cannot recover missed passages.</p>

<h2>5. Task 4 &mdash; Evidence Review, Claim Checks &amp; 12-Class Meeting Role Model</h2>
<p><b>Dynamic Comparison &amp; Claims (C01&ndash;C09):</b> Extracted payment fields matched <code>review_example.json</code> dynamically (v1: <code>2026-03-28</code>, v2: <code>2026-03-30</code>, petition date stays <code>missing</code>; never borrows invoice/due dates). Two-stage verifier combines deterministic checks (matter isolation redacting C07, attribution, amount/date mismatches catching counterfactual <b>C03=supported</b> vs <b>C04=unsupported</b>, missing-date negation) with local <code>MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli</code>. Result: <b>Accuracy = 1.0 (9/9)</b>, <b>FAR = 0.0 (0/6)</b>, supported accepted = <b>3/3</b>, needs_review = 0.</p>
<p><b>Meeting Role Classifier:</b> Fine-tuned <code>microsoft/deberta-v3-small</code> (bfloat16, inverse-sqrt class weights, context <code>PREV 2 turns || SPEAKER || TARGET || NEXT 1 turn</code>, zero forbidden metadata) on 80 train meetings (3,893 spans); selected strictly on 10 dev meetings (316 spans; best Epoch 3 <code>dev_macro_f1=0.8629</code>). Evaluated identically on 10 <code>public_eval</code> meetings (337 spans):</p>
<table>
  <tr><th>Model (public_eval, 12 classes)</th><th>Macro-F1</th><th>Accuracy</th><th>Strongest Roles (F1)</th><th>Weakest Roles (F1)</th></tr>
  <tr><td>Initial (untrained 12-label head)</td><td>0.0066</td><td>0.0415</td><td>RISK (0.0798)</td><td>11 roles (0.0000)</td></tr>
  <tr><td>Fine-tuned (Epoch 3)</td><td><b>0.8386</b> (+0.8320)</td><td><b>0.8131</b></td><td>LEGAL_REF 1.00, SCHED 1.00, LEGAL_INTERP 0.96, DEADLINE 0.96</td><td>DECISION 0.60, OTHER 0.61, DOC_STATUS 0.65</td></tr>
</table>
<p>Main confusion: 12 <code>DECISION</code> spans predicted as <code>OTHER</code>. Client A minutes use <b>predicted roles only</b> (45 spans): assignees/deadlines default to <code>not stated</code> (M08/M12), tentative <code>RECOMMENDATION</code>s stay separate from active <code>ACTION_ITEM</code>s (e.g., M10 demand-letter suggestion vs M11 rejection), and revision/cancellation cues flag superseded items. <b>Limit:</b> synthetic templates limit real-world generalization.</p>

<h2>6. Task 5 &mdash; Dependability, Benchmark &amp; Corpus Growth</h2>
<p>All <b>5/5 scenario checks</b> passed (<code>duplicate</code>, <code>revision</code>, <code>scope-a</code>, <code>scope-b</code>, <code>failure</code>): switching to <code>matter-b</code> excludes <code>A-CEDAR-741</code> and returns <code>HTTP 403</code> on Client A minutes/claims; switching Client A to v2 preserves old v1 links with <code>superseded_by="v2"</code>; corrupt PDFs and simulated unavailable reranker emit structured JSON diagnostics naming the failed step and recover gracefully.</p>
<table>
  <tr><th>Benchmark (Hybrid + Reranker, Q01&ndash;Q10 &times; 2 = 20 reqs)</th><th>Mean ms</th><th>Median ms</th><th>Peak RAM (MiB)</th><th>Parity</th></tr>
  <tr><td>Before (batch_size=1, FP32, no query cache)</td><td>308.92</td><td>185.44</td><td>1,493.91</td><td>ref</td></tr>
  <tr><td>After (batch_size=20, FP16, query cache ON)</td><td><b>72.21</b> (&minus;76.6%)</td><td><b>69.97</b> (&minus;62.3%)</td><td>1,604.16 (+7.4%)</td><td><b>True (KEEP)</b></td></tr>
</table>
<p><b>Growth (10&times;&ndash;100&times;):</b> Pure-Python <code>BM25Okapi</code> linear scoring slows first on CPU; at 100&times; (~100M words), exact <code>IndexFlatIP</code> scans and embedding build dominate. GPU accelerates offline embedding and online FP16 reranking, not Python BM25 or native PDF parsing. Next steps: <code>bm25s</code>/Lucene + FAISS IVF/HNSW.</p>
<p class="note"><b>Disclosure &amp; Assumptions:</b> Individual submission built with AI coding assistance for scaffolding, working around Windows App Control DLL blocks, and drafting documentation. All models, indexes, metrics, and checks were executed and verified locally on the supplied student pack (<code>applied-ai-assessment-five-days-v13</code>). No paid APIs, external SaaS, or login were used.</p>
"""


def main() -> None:
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    story = pymupdf.Story(html=HTML)
    writer = pymupdf.DocumentWriter(str(OUT_PDF))
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (30, 28, -30, -28)
    more = 1
    pages = 0
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
        pages += 1
    writer.close()
    assert pages <= 2, f"Technical report exceeded 2 pages ({pages})!"
    print(f"Generated {OUT_PDF} ({pages} page(s), {OUT_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
