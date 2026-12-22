"""Generate an illustrated PDF version of the Vaidh User's Guide (docs/USER_GUIDE.pdf)
embedding the real Retina screenshots from docs/screenshots/.
"""

from __future__ import annotations

from pathlib import Path
import io

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"
OUT_PDF = DOCS / "USER_GUIDE.pdf"

SECTIONS = [
    (
        "1. Document Ingestion & Source Verification",
        "Task 1 • Native PDF + EasyOCR fallback, NER chips, SHA-256 duplicate detection, and immutable v1/v2 version tracking.",
        "01_document_ingestion.png",
        [
            "Click any client PDF (petition.pdf, response_v1.pdf, response_v2.pdf) or public sample page to load its text and entities into the sticky right-hand Inspector.",
            "Click pastel NER chips (AMOUNT, DATE, PARTY, LAW, INVOICE) to highlight exact verbatim offsets inside the source quote box.",
            "Upload new PDFs (EN or HI+EN OCR) to test SHA-256 deduplication, OCR fallback, or corrupt-PDF structured error diagnostics.",
        ],
    ),
    (
        "1b. Rendered Original PDF Page Inspection",
        "Toggle between the highlighted verbatim quote and the actual physical PDF page image directly inside the Source Inspector.",
        "01b_inspector_pdf_view.png",
        [
            "Click 'View PDF page' in the Text Highlight card to inspect the original page visually alongside extracted text.",
            "Helps lawyers immediately spot OCR quirks, missing negations ('not' / 'NOT'), or misread invoice figures.",
        ],
    ),
    (
        "2. Legal Library Search & GraphRAG",
        "Tasks 2 & 3 • Search all 244 public records / 1,000,000 words with Sparse (BM25), Dense (BGE+FAISS), Hybrid (RRF), Reranker, and GraphRAG.",
        "02_library_search.png",
        [
            "Enter any legal question or click 'Derive question from Client A petition (Q10)' to search without typing.",
            "Answers cite [doc_id:passage] for every sentence, surface limiting evidence, and abstain when sources are insufficient.",
            "Blank metadata filters keep missing-metadata records (use 'Load Q09' to inspect the Contract Act statutory extract).",
        ],
    ),
    (
        "3. Case Review — Dynamic Payment Comparison & Claims (C01–C09)",
        "Task 4 Part 1 • Side-by-side comparison of petition vs reply with counterfactual claim verification (C03 vs C04).",
        "03_case_review.png",
        [
            "Comparison fields are extracted dynamically from the selected PDFs; the petition's omitted payment date stays 'missing'.",
            "Click any payment cell or claim evidence link to highlight the exact source sentence in the Inspector.",
            "Claim C07 rejects cross-matter Matter B evidence without exposing private text.",
        ],
    ),
    (
        "3b. Switching to Corrected Reply (v2) & Archived Citations",
        "Task 1 & Task 5 • Selecting v2 updates current comparison while keeping old v1 citations pinned with a superseded banner.",
        "03b_case_review_v2_superseded.png",
        [
            "Switching Reply copy to 'v2 (30 Mar)' updates the table and turns C04 unsupported while keeping C03 supported against v1.",
            "Clicking 'Open archived v1 citation (28 Mar)' still opens response_v1.pdf with an amber 'Archived v1' warning.",
        ],
    ),
    (
        "4. Legal Meeting Minutes (Fine-Tuned 12-Class Classifier)",
        "Task 4 Part 2 • Grounded Client A minutes generated strictly from fine-tuned microsoft/deberta-v3-small predictions.",
        "04_meeting_minutes.png",
        [
            "Separates Pending Actions, Decisions, Required Documents, Recommendations (Not Active), Events & Deadlines, and Facts/Law.",
            "Owners and deadlines appear only when explicitly stated; otherwise 'not stated'. Click any card to highlight the transcript turn.",
        ],
    ),
    (
        "5. System Stats, Ablations & Dependability",
        "Task 5 • Live evaluation dashboard loaded directly from artifacts/eval/ JSON logs.",
        "05_system_stats.png",
        [
            "Displays before/after latency & RAM benchmark (-76.6% mean latency with quality parity), 5/5 scenario checks, and Task 2–4 tables.",
            "Toggle 'Sim Failure' to test graceful degraded fallback when the preferred reranker model is unavailable.",
        ],
    ),
    (
        "6. Strict Client Isolation (Matter B)",
        "Task 5 • Switching to Matter B blocks Client A's documents, claim checks, meeting transcript, minutes, and caches (HTTP 403).",
        "06_client_b_isolation.png",
        [
            "Even though client_a_meeting.txt is in the public_eval split, Vaidh treats it as strictly private Matter A evidence.",
            "Client B sees only shared public law and Matter B's own files (Malabar Trading / Coastal Devices), never A-CEDAR-741.",
        ],
    ),
]


def main() -> None:
    doc = pymupdf.open()
    page_w, page_h = pymupdf.paper_size("a4")  # 595 x 842 pt
    margin = 36

    # Cover / Intro Banner on Page 1
    p = doc.new_page(width=page_w, height=page_h)
    # Soft ivory background
    p.draw_rect(pymupdf.Rect(0, 0, page_w, page_h), color=None, fill=(0.98, 0.976, 0.965))
    # Deep navy accent stripe
    p.draw_rect(pymupdf.Rect(0, 0, page_w, 8), color=None, fill=(0.118, 0.227, 0.541))

    y = 38
    p.insert_text((margin, y), "VAIDH", fontsize=11, fontname="helv", color=(0.118, 0.227, 0.541))
    p.insert_text((margin + 46, y), "•  USER'S GUIDE & VISUAL WALKTHROUGH", fontsize=9, fontname="helv", color=(0.42, 0.45, 0.5))
    y += 26
    p.insert_text((margin, y), "Local Legal AI Workbench", fontsize=22, fontname="tiro", color=(0.067, 0.094, 0.153))
    y += 18
    p.insert_text(
        (margin, y),
        "Launch: .venv\\Scripts\\uvicorn backend.main:app --host 127.0.0.1 --port 8000   →   http://127.0.0.1:8000",
        fontsize=8.5,
        fontname="cour",
        color=(0.25, 0.28, 0.34),
    )
    y += 22

    # Place 2 sections per A4 page for crisp, readable large screenshots
    for idx, (title, subtitle, img_name, bullets) in enumerate(SECTIONS):
        if idx > 0 and idx % 2 == 0:
            p = doc.new_page(width=page_w, height=page_h)
            p.draw_rect(pymupdf.Rect(0, 0, page_w, page_h), color=None, fill=(0.98, 0.976, 0.965))
            p.draw_rect(pymupdf.Rect(0, 0, page_w, 6), color=None, fill=(0.118, 0.227, 0.541))
            y = 34
        elif idx % 2 == 1:
            y = 432

        # Thin section divider
        p.draw_line((margin, y - 8), (page_w - margin, y - 8), color=(0.86, 0.87, 0.89), width=0.7)
        p.insert_text((margin, y + 6), title, fontsize=12.5, fontname="tiro", color=(0.067, 0.094, 0.153))
        p.insert_text((margin, y + 19), subtitle, fontsize=7.6, fontname="helv", color=(0.35, 0.39, 0.45))

        img_path = SHOTS / img_name
        img_top = y + 26
        max_w = page_w - 2 * margin
        max_h = 285 if idx >= 2 else 258
        if img_path.exists():
            rect = pymupdf.Rect(margin, img_top, margin + max_w, img_top + max_h)
            p.draw_rect(rect + (-1, -1, 1, 1), color=(0.85, 0.86, 0.89), fill=(1, 1, 1), width=0.8)
            im = Image.open(img_path).convert("RGB")
            if im.width > 1600:
                new_h = int(im.height * 1600 / im.width)
                im = im.resize((1600, new_h), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=86, optimize=True)
            p.insert_image(rect, stream=buf.getvalue(), keep_proportion=True)
            img_bottom = img_top + max_h + 10
        else:
            img_bottom = img_top + 20

        by = img_bottom
        for b in bullets:
            tb = pymupdf.Rect(margin + 8, by, page_w - margin, by + 26)
            p.insert_text((margin, by + 8), "•", fontsize=8, fontname="helv", color=(0.118, 0.227, 0.541))
            p.insert_textbox(tb, b, fontsize=7.4, fontname="helv", color=(0.22, 0.25, 0.31), lineheight=1.22)
            by += 18 if len(b) < 120 else 23

    # Footer page numbers
    for i, pg in enumerate(doc, 1):
        pg.insert_text(
            (page_w / 2 - 22, page_h - 16),
            f"Page {i} of {len(doc)}",
            fontsize=7,
            fontname="helv",
            color=(0.48, 0.51, 0.56),
        )

    doc.save(str(OUT_PDF), deflate=True, garbage=4)
    doc.close()
    print(f"Saved {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes, {(len(SECTIONS)+1)//2} pages)")


if __name__ == "__main__":
    main()
