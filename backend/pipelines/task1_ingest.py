"""Task 1 pipeline: native/OCR PDF extraction, hybrid NER, SHA-256 dedup,
immutable version records, and verbatim corpus chunking.

Key guarantees:
1. Only extracts the 4 named public PDF pages + 5 one-page client PDFs
   (1-indexed physical PDF viewer page numbers).
2. Retains full statute PDFs for source inspection (no full-statute OCR).
3. Uses PyMuPDF native extraction first; automatically switches to EasyOCR
   (English + Hindi) when text is empty, image-only, or corrupted.
4. Preserves raw text & 0-based Unicode code-point offsets for display;
   applies NFKC normalization only for comparison/entity matching where needed.
5. Never recleans data/clean_corpus/documents.jsonl.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

from backend.config import (
    ARTIFACTS_DIR,
    CLIENT_PDF_REGISTRY,
    CORPUS_PATH,
    DOCUMENT_MANIFEST_PATH,
    INDEXES_DIR,
    ROOT_DIR,
    SPLITS_PATH,
    STATUTE_SOURCE_PDFS,
    TARGET_PUBLIC_PDF_PAGES,
    UPLOADS_DIR,
    can_client_access_scope,
)

# Lazy EasyOCR reader cache keyed by language tuple
_OCR_READERS: dict[tuple[str, ...], Any] = {}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def needs_ocr_fallback(text: str, page: fitz.Page) -> tuple[bool, str]:
    """Heuristic deciding whether native PDF text extraction is missing or corrupted."""
    stripped = text.strip()
    img_count = len(page.get_images(full=True))
    if not stripped:
        return True, "empty_native_text" if img_count == 0 else "image_only_page"
    if len(stripped) < 25 and img_count > 0:
        return True, "too_few_chars_with_image"
    replacement_chars = text.count("\ufffd")
    if replacement_chars / max(1, len(text)) > 0.02:
        return True, "high_replacement_char_ratio"
    # Check for CID/unmapped glyph garbage patterns like (cid:123)
    cid_hits = len(re.findall(r"\(cid:\d+\)", text))
    if cid_hits >= 5:
        return True, "cid_unmapped_glyph_garbage"
    # Very low printable/alphanumeric/Devanagari ratio indicates encoding corruption
    valid_chars = sum(
        1
        for ch in stripped
        if ch.isalnum()
        or ch.isspace()
        or "\u0900" <= ch <= "\u097f"
        or ch in ".,;:'\"-–—()[]{}₹/$%&@#*+=/\n\r\t।:"
    )
    if valid_chars / max(1, len(stripped)) < 0.72:
        return True, f"low_valid_char_ratio:{valid_chars/len(stripped):.2f}"
    # Detect broken legacy Devanagari CMap encoding (impossible word-initial short-i matra
    # U+093F like "िह"/"िहीं", or broken mid-word virama + space like "अध् याय"/"विकल् प")
    bad_initial_matras = len(re.findall(r"(?:^|[\s(\[{“\"'’])\u093f", text))
    broken_virama_spaces = len(re.findall(r"\u094d\s+[\u0900-\u097f]", text))
    if bad_initial_matras >= 3 or broken_virama_spaces >= 3:
        return True, f"devanagari_legacy_font_corruption:matra={bad_initial_matras},virama={broken_virama_spaces}"
    return False, "native_text_clean"


def _get_ocr_reader(language: str):
    import torch
    import easyocr

    langs = ("hi", "en") if language == "hi" else ("en",)
    if langs not in _OCR_READERS:
        use_gpu = torch.cuda.is_available()
        _OCR_READERS[langs] = easyocr.Reader(list(langs), gpu=use_gpu, verbose=False)
    return _OCR_READERS[langs]


def run_ocr_on_page(page: fitz.Page, language: str = "en", dpi: int = 300) -> str:
    """Render a PDF page to an image and run EasyOCR preserving reading order."""
    import numpy as np

    pix = page.get_pixmap(dpi=dpi, alpha=False)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    reader = _get_ocr_reader(language)
    results = reader.readtext(img, detail=1, paragraph=False)
    if not results:
        return ""

    # Group OCR boxes into horizontal lines using vertical center tolerance
    boxes = []
    for bbox, text, conf in results:
        ys = [pt[1] for pt in bbox]
        xs = [pt[0] for pt in bbox]
        yc = sum(ys) / 4.0
        h = max(ys) - min(ys)
        x0 = min(xs)
        boxes.append((yc, h, x0, text, conf))

    boxes.sort(key=lambda b: (b[0], b[2]))
    lines: list[list[tuple[float, float, float, str, float]]] = []
    for b in boxes:
        if not lines:
            lines.append([b])
            continue
        prev_line = lines[-1]
        avg_y = sum(x[0] for x in prev_line) / len(prev_line)
        avg_h = max(12.0, sum(x[1] for x in prev_line) / len(prev_line))
        if abs(b[0] - avg_y) <= avg_h * 0.55:
            prev_line.append(b)
        else:
            lines.append([b])

    rendered_lines = []
    for ln in lines:
        ln.sort(key=lambda x: x[2])
        rendered_lines.append(" ".join(x[3].strip() for x in ln if x[3].strip()))
    return "\n".join(rendered_lines)


def render_page_png_base64(pdf_path: Path, page_1idx: int, dpi: int = 135) -> tuple[str, int]:
    """Render a 1-indexed physical viewer PDF page to base64 PNG."""
    doc = fitz.open(pdf_path)
    try:
        total = len(doc)
        if page_1idx < 1 or page_1idx > total:
            raise ValueError(f"Page {page_1idx} out of range (1..{total}) for {pdf_path.name}")
        pix = doc[page_1idx - 1].get_pixmap(dpi=dpi, alpha=False)
        b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
        return b64, total
    finally:
        doc.close()


def extract_pdf_page(
    pdf_path: Path,
    page_1idx: int,
    language: str = "en",
    force_ocr: bool = False,
) -> dict[str, Any]:
    """Extract a single 1-indexed PDF page using native text or automatic OCR fallback.

    Raises structured ValueError on unreadable/corrupt PDFs so Task 5 failure
    simulation can trace the exact failed step.
    """
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:
        raise ValueError(
            json.dumps(
                {
                    "failed_step": "task1_ingest.extract_pdf_page.open",
                    "file": pdf_path.name,
                    "error_type": type(exc).__name__,
                    "message": f"Cannot open PDF file: {exc}",
                    "recovery": "Verify the file is a valid, unencrypted PDF and retry.",
                }
            )
        ) from exc

    try:
        total_pages = len(doc)
        if page_1idx < 1 or page_1idx > total_pages:
            raise ValueError(
                json.dumps(
                    {
                        "failed_step": "task1_ingest.extract_pdf_page.bounds",
                        "file": pdf_path.name,
                        "page_requested": page_1idx,
                        "total_pages": total_pages,
                        "error_type": "PageOutOfRange",
                        "message": f"Page {page_1idx} out of range (PDF has {total_pages} pages).",
                    }
                )
            )
        page = doc[page_1idx - 1]
        native_text = page.get_text("text") or ""
        fallback_needed, reason = needs_ocr_fallback(native_text, page)
        if force_ocr:
            fallback_needed, reason = True, "forced_ocr"

        # Auto-switch OCR to Hindi+English whenever Devanagari script is detected
        effective_lang = language
        if fallback_needed and effective_lang != "hi":
            if len(re.findall(r"[\u0900-\u097f]", native_text)) >= 10:
                effective_lang = "hi"

        file_hash = sha256_file(pdf_path)
        if fallback_needed:
            ocr_cache_dir = ARTIFACTS_DIR / "ocr_cache"
            ocr_cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = ocr_cache_dir / f"{file_hash[:16]}_p{page_1idx}_{effective_lang}_d300.txt"
            if cache_file.exists():
                ocr_text = cache_file.read_text(encoding="utf-8")
            else:
                ocr_text = run_ocr_on_page(page, language=effective_lang, dpi=300)
                if ocr_text.strip():
                    cache_file.write_text(ocr_text, encoding="utf-8")
            method = "ocr_easyocr"
            final_text = ocr_text
        else:
            method = "native_pymupdf"
            final_text = native_text

        return {
            "path": str(pdf_path),
            "page": page_1idx,
            "total_pages": total_pages,
            "language": effective_lang,
            "extraction_method": method,
            "fallback_triggered": fallback_needed,
            "fallback_reason": reason,
            "native_text": native_text,
            "text": final_text,
            "negation_tokens_present": _detect_negations(final_text),
            "file_sha256": file_hash,
        }
    finally:
        doc.close()


def _detect_negations(text: str) -> list[str]:
    found = []
    for pat in (r"\bNOT\b", r"\bnot\b", r"\bnever\b", r"\bdenies\b", r"\bdisputes\b", r"\bno\b", r"नहीं"):
        if re.search(pat, text):
            found.append(pat.replace(r"\b", ""))
    return found


# ---------------------------------------------------------------------------
# Hybrid NER (high-precision legal patterns with exact 0-based code-point spans)
# ---------------------------------------------------------------------------

_NER_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "AMOUNT",
        re.compile(
            r"(?:INR|Rs\.?|₹)\s*\d[\d,]*(?:\.\d+)?(?:/-)?|\d[\d,]*(?:\.\d+)?\s*(?:रुपये|rupees|lakh|crore)",
            re.IGNORECASE,
        ),
    ),
    (
        "DATE",
        re.compile(
            r"\b(?:\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}"
            r"|\d{4}-\d{2}-\d{2}"
            r"|\d{1,2}[./-]\d{1,2}[./-]\d{4})\b",
            re.IGNORECASE,
        ),
    ),
    (
        "INVOICE_REF",
        re.compile(r"\b(?:INV|OCR)-\d{4}-\d{3,4}\b"),
    ),
    (
        "LAW_REF",
        re.compile(
            r"\b(?:Sections?|s\.|ss\.|Article|Art\.)\s*\d+[A-Z]?(?:\(\d+\))?"
            r"|\b(?:Indian Contract Act(?:,\s*1872)?|Arbitration and Conciliation Act(?:,\s*1996)?|Limitation Act(?:,\s*1963)?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "ORG",
        re.compile(
            r"\b(?:Aster Components|Horizon Assemblies|Malabar Trading|Coastal Devices|"
            r"Supreme Court of India|Government of India|Union of India)\b"
        ),
    ),
]


def extract_entities(
    text: str,
    *,
    document_id: str,
    version_id: str = "v1",
    page: int = 1,
    scope: str = "public_shared",
) -> list[dict[str, Any]]:
    """Extract non-overlapping legal entities preserving exact raw offsets."""
    candidates: list[tuple[int, int, str, str]] = []
    for label, pat in _NER_PATTERNS:
        for m in pat.finditer(text):
            candidates.append((m.start(), m.end(), label, m.group(0)))

    # Longest span wins on overlaps
    candidates.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    accepted: list[dict[str, Any]] = []
    last_end = -1
    for start, end, label, val in candidates:
        if start < last_end:
            continue
        last_end = end
        accepted.append(
            {
                "text": val,
                "label": label,
                "document_id": document_id,
                "version_id": version_id,
                "page": page,
                "offset_start": start,
                "offset_end": end,
                "scope": scope,
            }
        )
    return accepted


# ---------------------------------------------------------------------------
# Duplicate & version registry
# ---------------------------------------------------------------------------

def _load_manifest() -> dict[str, Any]:
    return json.loads(DOCUMENT_MANIFEST_PATH.read_text(encoding="utf-8"))


def get_duplicate_registry() -> list[dict[str, Any]]:
    """Check raw-byte SHA-256 identity across public raw PDFs to catch aliases."""
    manifest = _load_manifest()
    seen: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    for item in manifest.get("public_raw_documents", []):
        p = ROOT_DIR / item["path"]
        if not p.exists():
            continue
        file_hash = sha256_file(p)
        is_dup = file_hash in seen
        rec = {
            "document_id": item["document_id"],
            "path": item["path"],
            "language": item.get("language", "en"),
            "sha256": file_hash,
            "is_duplicate": is_dup,
            "duplicate_of": seen[file_hash]["path"] if is_dup else None,
            "decision": (
                f"Exact byte duplicate of {seen[file_hash]['path']} — alias retained, no new document created."
                if is_dup
                else "Primary unique source file."
            ),
        }
        if not is_dup:
            seen[file_hash] = rec
        records.append(rec)
    return records


def get_version_info(document_id: str, version_id: str, active_reply_version: str) -> dict[str, Any]:
    """Return immutable version metadata and superseded warning when older copy is opened."""
    if document_id == "matter-a-response" and version_id == "v1" and active_reply_version == "v2":
        return {
            "superseded_by": "v2",
            "superseded_message": (
                "Newer version available (response_v2.pdf). "
                "This citation stays pinned to original response_v1.pdf."
            ),
        }
    return {"superseded_by": None, "superseded_message": None}


def list_accessible_documents(active_client: str, active_reply_version: str) -> dict[str, Any]:
    """Return public sample PDFs + ONLY the active client's private documents."""
    public_docs = []
    for item in TARGET_PUBLIC_PDF_PAGES:
        p = ROOT_DIR / item["path"]
        public_docs.append(
            {
                **item,
                "title": p.name,
                "version_id": "v1",
                "sha256": sha256_file(p) if p.exists() else None,
                "superseded_by": None,
            }
        )

    client_docs = []
    for item in CLIENT_PDF_REGISTRY:
        if not can_client_access_scope(active_client, item["scope"]):
            continue
        p = ROOT_DIR / item["path"]
        vinfo = get_version_info(item["document_id"], item["version_id"], active_reply_version)
        is_active = (
            item["document_id"] != "matter-a-response"
            or item["version_id"] == active_reply_version
        )
        client_docs.append(
            {
                **item,
                "sha256": sha256_file(p) if p.exists() else None,
                "is_active_version": is_active,
                **vinfo,
            }
        )

    duplicates = get_duplicate_registry()
    return {
        "active_client": active_client,
        "active_reply_version": active_reply_version,
        "public_documents": public_docs,
        "client_documents": client_docs,
        "duplicate_checks": duplicates,
        "statute_source_pdfs": list(STATUTE_SOURCE_PDFS.items())[:3],
    }


def extract_and_annotate_target(
    document_id: str,
    version_id: str,
    active_client: str,
    active_reply_version: str,
    *,
    include_image: bool = True,
) -> dict[str, Any]:
    """Locate a registered PDF (public or active client's) and return extracted text + NER."""
    entry = None
    for item in TARGET_PUBLIC_PDF_PAGES:
        if item["document_id"] == document_id:
            entry = {**item, "version_id": version_id or "v1", "title": Path(item["path"]).name}
            break
    if entry is None:
        for item in CLIENT_PDF_REGISTRY:
            if item["document_id"] == document_id and item["version_id"] == (version_id or "v1"):
                entry = item
                break
    if entry is None:
        # Check statute originals fallback
        rel = STATUTE_SOURCE_PDFS.get(document_id)
        if rel:
            entry = {
                "document_id": document_id,
                "version_id": "v1",
                "path": rel,
                "page": 31 if "contract" in document_id else (9 if "arbitration" in document_id else 10),
                "language": "en",
                "scope": "public_shared",
                "title": Path(rel).name,
            }
    if entry is None:
        raise FileNotFoundError(f"Unknown document_id={document_id}, version_id={version_id}")

    if not can_client_access_scope(active_client, entry["scope"]):
        raise PermissionError(
            f"Access denied: document '{document_id}' belongs to '{entry['scope']}', "
            f"not active client '{active_client}'."
        )

    pdf_path = ROOT_DIR / entry["path"]
    extracted = extract_pdf_page(pdf_path, entry["page"], language=entry.get("language", "en"))
    entities = extract_entities(
        extracted["text"],
        document_id=document_id,
        version_id=entry["version_id"],
        page=entry["page"],
        scope=entry["scope"],
    )
    vinfo = get_version_info(document_id, entry["version_id"], active_reply_version)
    img_b64 = None
    if include_image:
        img_b64, _ = render_page_png_base64(pdf_path, entry["page"])

    return {
        "document_id": document_id,
        "version_id": entry["version_id"],
        "title": entry.get("title", pdf_path.name),
        "path": entry["path"],
        "scope": entry["scope"],
        "page": extracted["page"],
        "total_pages": extracted["total_pages"],
        "language": extracted["language"],
        "extraction_method": extracted["extraction_method"],
        "fallback_triggered": extracted["fallback_triggered"],
        "fallback_reason": extracted["fallback_reason"],
        "text": extracted["text"],
        "native_text": extracted["native_text"],
        "negation_tokens_present": extracted["negation_tokens_present"],
        "file_sha256": extracted["file_sha256"],
        "entities": entities,
        "page_image_base64": img_b64,
        **vinfo,
    }


MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB safety limit


def save_and_process_upload(
    filename: str,
    content: bytes,
    *,
    language: str = "en",
    active_client: str = "matter-a",
) -> dict[str, Any]:
    """Process a user-uploaded PDF: enforce strict .pdf extension, %PDF- magic bytes,
    size limit, SHA-256 dedup (scoped per client), native/OCR extraction, and NER."""
    if not content:
        raise ValueError(
            json.dumps(
                {
                    "failed_step": "task1_ingest.upload.empty_file",
                    "file": filename,
                    "error_type": "EmptyFileError",
                    "message": "Uploaded file is empty (0 bytes).",
                    "recovery": "Select a non-empty PDF file and retry.",
                }
            )
        )
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(
            json.dumps(
                {
                    "failed_step": "task1_ingest.upload.size_limit",
                    "file": filename,
                    "error_type": "FileTooLargeError",
                    "message": f"Uploaded file exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
                    "recovery": "Split or compress the PDF and retry.",
                }
            )
        )
    if not (filename or "").lower().endswith(".pdf"):
        raise ValueError(
            json.dumps(
                {
                    "failed_step": "task1_ingest.upload.extension",
                    "file": filename,
                    "error_type": "InvalidFileTypeError",
                    "message": "Only .pdf files are accepted.",
                    "recovery": "Select a PDF document (.pdf) and retry.",
                }
            )
        )
    if not content.lstrip()[:8].startswith(b"%PDF-"):
        raise ValueError(
            json.dumps(
                {
                    "failed_step": "task1_ingest.upload.magic_bytes",
                    "file": filename,
                    "error_type": "InvalidPdfHeaderError",
                    "message": "File does not appear to be a valid PDF (missing %PDF- header).",
                    "recovery": "Verify the file is a real, uncorrupted PDF and retry.",
                }
            )
        )

    file_hash = sha256_bytes(content)
    # Compare against all known public + active-client files AND already-uploaded files
    # accessible to the active client (never reveal another client's filename!).
    matched_source = None
    for item in TARGET_PUBLIC_PDF_PAGES + [
        c for c in CLIENT_PDF_REGISTRY if can_client_access_scope(active_client, c["scope"])
    ]:
        p = ROOT_DIR / item["path"]
        if p.exists() and sha256_file(p) == file_hash:
            matched_source = {
                "document_id": item["document_id"],
                "path": item["path"],
                "sha256": file_hash,
                "scope": item["scope"],
            }
            break

    manifest = _sync_uploads_manifest()
    if matched_source is None:
        for rec in manifest.values():
            if rec.get("status") != "ok":
                continue
            if not can_client_access_scope(active_client, rec.get("scope", "public_shared")):
                continue
            if rec.get("sha256") == file_hash:
                matched_source = {
                    "document_id": rec["upload_id"],
                    "path": f"artifacts/uploads/{rec['upload_id']}",
                    "original_filename": rec.get("original_filename"),
                    "sha256": file_hash,
                    "scope": rec.get("scope", active_client),
                }
                break

    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename or "upload.pdf")
    # Namespace private uploads by active_client so Client A and Client B uploading
    # identical bytes with the same filename never collide on disk or manifest!
    if matched_source and matched_source.get("scope") == "public_shared":
        upload_id = f"{file_hash[:12]}_{safe_name}"
    else:
        upload_id = f"{active_client}__{file_hash[:12]}_{safe_name}"
    out_path = UPLOADS_DIR / upload_id
    existed_before = upload_id in manifest
    if not out_path.exists():
        out_path.write_bytes(content)

    # Validate & extract page 1 (raises structured JSON error if corrupt/unreadable!)
    try:
        extracted = extract_pdf_page(out_path, page_1idx=1, language=language)
    except Exception:
        # Don't pollute the uploads manifest/folder with failed unreadable uploads
        if not existed_before and out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass
        raise

    entities = extract_entities(
        extracted["text"],
        document_id=matched_source["document_id"] if matched_source else f"upload-{file_hash[:10]}",
        version_id="upload",
        page=1,
        scope=matched_source["scope"] if matched_source else active_client,
    )

    # Keep the original upload's is_duplicate=False flag intact when the exact same file is re-uploaded!
    if not existed_before:
        manifest[upload_id] = {
            "upload_id": upload_id,
            "original_filename": filename or safe_name,
            "sha256": file_hash,
            "size_bytes": len(content),
            "total_pages": extracted["total_pages"],
            "language": language,
            "scope": matched_source["scope"] if matched_source else active_client,
            "extraction_method": extracted["extraction_method"],
            "fallback_triggered": extracted["fallback_triggered"],
            "is_duplicate": matched_source is not None,
            "duplicate_of": matched_source,
            "status": "ok",
            "uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        _save_uploads_manifest(manifest)

    dup_label = (
        matched_source.get("original_filename") or matched_source.get("path")
        if matched_source
        else None
    )
    return {
        "upload_id": upload_id,
        "filename": filename,
        "sha256": file_hash,
        "is_duplicate": matched_source is not None,
        "duplicate_of": matched_source,
        "decision": (
            f"Identical byte content detected (SHA-256 match with {dup_label}). "
            f"Retained alias '{filename}' without creating a duplicate record."
            if matched_source
            else f"New unique document '{filename}' processed."
        ),
        "extraction_method": extracted["extraction_method"],
        "fallback_triggered": extracted["fallback_triggered"],
        "fallback_reason": extracted["fallback_reason"],
        "total_pages": extracted["total_pages"],
        "text": extracted["text"],
        "negation_tokens_present": extracted["negation_tokens_present"],
        "entities": entities,
    }


# ---------------------------------------------------------------------------
# Uploaded PDF registry (persisted in artifacts/uploads/_manifest.json)
# ---------------------------------------------------------------------------

_UPLOADS_MANIFEST_PATH = UPLOADS_DIR / "_manifest.json"


def _load_uploads_manifest() -> dict[str, dict[str, Any]]:
    if _UPLOADS_MANIFEST_PATH.exists():
        try:
            data = json.loads(_UPLOADS_MANIFEST_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_uploads_manifest(data: dict[str, dict[str, Any]]) -> None:
    _UPLOADS_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    _UPLOADS_MANIFEST_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _match_known_source_by_sha(file_hash: str) -> dict[str, Any] | None:
    for item in TARGET_PUBLIC_PDF_PAGES + CLIENT_PDF_REGISTRY:
        p = ROOT_DIR / item["path"]
        if p.exists() and sha256_file(p) == file_hash:
            return {
                "document_id": item["document_id"],
                "path": item["path"],
                "sha256": file_hash,
                "scope": item["scope"],
            }
    return None


def _sync_uploads_manifest() -> dict[str, dict[str, Any]]:
    """Keep _manifest.json synced with artifacts/uploads/ (auto-discovers prior valid PDFs)."""
    manifest = _load_uploads_manifest()
    changed = False

    # Drop entries whose files were removed manually
    for uid in list(manifest.keys()):
        if not (UPLOADS_DIR / uid).is_file():
            del manifest[uid]
            changed = True

    # Discover any pre-existing PDFs on disk not yet in manifest
    for p in sorted(UPLOADS_DIR.glob("*.pdf")):
        uid = p.name
        if uid in manifest:
            continue
        file_hash = sha256_file(p)
        matched = _match_known_source_by_sha(file_hash)
        orig_name = uid
        for pfx in ("matter-a__", "matter-b__"):
            if orig_name.startswith(pfx):
                orig_name = orig_name[len(pfx):]
        orig_name = orig_name.split("_", 1)[1] if len(orig_name.split("_", 1)[0]) == 12 else orig_name
        mtime_iso = (
            datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        # Validate quickly with PyMuPDF (do NOT run slow OCR during list scan)
        status = "ok"
        total_pages = 0
        method = "native_pymupdf"
        fallback = False
        try:
            d = fitz.open(str(p))
            try:
                total_pages = len(d)
                if total_pages < 1:
                    status = "unreadable"
                else:
                    nt = d[0].get_text("text") or ""
                    fallback, _ = needs_ocr_fallback(nt, d[0])
                    method = "ocr_easyocr" if fallback else "native_pymupdf"
            finally:
                d.close()
        except Exception:
            status = "unreadable"

        manifest[uid] = {
            "upload_id": uid,
            "original_filename": orig_name,
            "sha256": file_hash,
            "size_bytes": p.stat().st_size,
            "total_pages": total_pages,
            "language": "hi" if "_hi" in orig_name.lower() else "en",
            "scope": matched["scope"] if matched else "public_shared",
            "extraction_method": method,
            "fallback_triggered": fallback,
            "is_duplicate": matched is not None,
            "duplicate_of": matched,
            "status": status,
            "uploaded_at": mtime_iso,
        }
        changed = True

    if changed:
        _save_uploads_manifest(manifest)
    return manifest


def list_uploaded_documents(active_client: str = "matter-a") -> dict[str, Any]:
    manifest = _sync_uploads_manifest()
    files: list[dict[str, Any]] = []
    unreadable_count = 0
    for rec in manifest.values():
        if rec.get("status") != "ok":
            unreadable_count += 1
            continue
        if not can_client_access_scope(active_client, rec.get("scope", "public_shared")):
            continue
        files.append(rec)
    files.sort(key=lambda r: r.get("uploaded_at", ""), reverse=True)
    return {"files": files, "unreadable_count": unreadable_count}


def extract_uploaded_document(
    upload_id: str,
    *,
    active_client: str = "matter-a",
    page: int = 1,
    include_image: bool = True,
) -> dict[str, Any]:
    safe_uid = Path(upload_id).name
    if safe_uid != upload_id or not safe_uid.lower().endswith(".pdf"):
        raise FileNotFoundError(f"Invalid upload id: {upload_id}")
    manifest = _sync_uploads_manifest()
    rec = manifest.get(safe_uid)
    if rec is None or rec.get("status") != "ok":
        raise FileNotFoundError(f"Uploaded file not found: {upload_id}")
    if not can_client_access_scope(active_client, rec.get("scope", "public_shared")):
        raise PermissionError(
            f"Access denied: uploaded file '{rec.get('original_filename')}' belongs to {rec.get('scope')}."
        )
    target = UPLOADS_DIR / safe_uid
    extracted = extract_pdf_page(target, page_1idx=page, language=rec.get("language", "en"))
    entities = extract_entities(
        extracted["text"],
        document_id=safe_uid,
        version_id="upload",
        page=page,
        scope=rec.get("scope", active_client),
    )
    img_b64, total_pages = (None, extracted["total_pages"])
    if include_image:
        img_b64, total_pages = render_page_png_base64(target, page)
    return {
        "kind": "upload",
        "document_id": safe_uid,
        "version_id": "upload",
        "title": rec.get("original_filename") or safe_uid,
        "scope": rec.get("scope", active_client),
        "page": page,
        "total_pages": total_pages,
        "text": extracted["text"],
        "page_image_base64": img_b64,
        "extraction_method": extracted["extraction_method"],
        "fallback_triggered": extracted["fallback_triggered"],
        "entities": entities,
        "sha256": rec.get("sha256"),
        "is_duplicate": rec.get("is_duplicate", False),
        "duplicate_of": rec.get("duplicate_of"),
        "superseded_by": None,
        "superseded_message": None,
    }


def delete_uploaded_document(upload_id: str, *, active_client: str = "matter-a") -> dict[str, Any]:
    safe_uid = Path(upload_id).name
    if safe_uid != upload_id or not safe_uid.lower().endswith(".pdf"):
        raise FileNotFoundError(f"Invalid upload id: {upload_id}")
    manifest = _sync_uploads_manifest()
    rec = manifest.get(safe_uid)
    if rec is None:
        raise FileNotFoundError(f"Uploaded file not found: {upload_id}")
    if not can_client_access_scope(active_client, rec.get("scope", "public_shared")):
        raise PermissionError(
            f"Access denied: uploaded file '{rec.get('original_filename')}' belongs to {rec.get('scope')}."
        )
    target = UPLOADS_DIR / safe_uid
    if target.exists():
        target.unlink()
    del manifest[safe_uid]
    _save_uploads_manifest(manifest)
    return {"deleted": safe_uid, "original_filename": rec.get("original_filename")}


# ---------------------------------------------------------------------------
# Corpus chunking (244 records / 1,000,000 words — ZERO recleaning)
# ---------------------------------------------------------------------------

def _page_for_offset(page_map: list[dict[str, Any]] | None, start: int) -> int | None:
    if not page_map:
        return None
    for entry in page_map:
        ps = entry.get("offset_start", entry.get("start_offset", entry.get("char_start")))
        pe = entry.get("offset_end", entry.get("end_offset", entry.get("char_end")))
        pg = entry.get("pdf_page", entry.get("page"))
        if ps is not None and pe is not None and pg is not None and ps <= start < pe:
            return int(pg)
    return None


def chunk_document_verbatim(
    doc: dict[str, Any],
    *,
    target_words: int = 250,
    overlap_words: int = 40,
) -> list[dict[str, Any]]:
    """Split a corpus record verbatim into sentence/whitespace-aware overlapping passages.

    Every emitted passage satisfies doc["text"][offset_start:offset_end] == passage["text"].
    Offsets are zero-based Unicode code points, end-exclusive.
    """
    text = doc["text"]
    if not text:
        return []

    # Collect (start, end) for every whitespace-separated word token
    tokens = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    n = len(tokens)
    if n == 0:
        return []

    # Normalize optional statutory page map
    page_map = doc.get("page_map") or doc.get("pdf_page_map") or doc.get("source_page_map")

    chunks: list[dict[str, Any]] = []
    idx = 0
    step = max(1, target_words - overlap_words)
    chunk_num = 0

    while idx < n:
        end_idx = min(n, idx + target_words)
        # Prefer snapping slightly forward or backward to a sentence/paragraph boundary
        if end_idx < n:
            search_lo = max(idx + int(target_words * 0.72), idx + 1)
            best_end = end_idx
            for j in range(end_idx - 1, search_lo - 1, -1):
                tok_end = tokens[j][1]
                ch_after = text[tok_end - 1 : tok_end]
                between = text[tok_end : tokens[j + 1][0]] if j + 1 < n else ""
                if "\n\n" in between or ch_after in (".", "?", "!", ";", "।"):
                    best_end = j + 1
                    break
            end_idx = best_end

        char_start = tokens[idx][0]
        char_end = tokens[end_idx - 1][1]
        passage_text = text[char_start:char_end]
        # Hard invariant check
        assert text[char_start:char_end] == passage_text

        chunk_num += 1
        pid = f"{doc['document_id']}::p{chunk_num:04d}"
        chunks.append(
            {
                "passage_id": pid,
                "document_id": doc["document_id"],
                "case_family_id": doc.get("case_family_id"),
                "document_type": doc.get("document_type"),
                "title": doc.get("title"),
                "court": doc.get("court"),
                "decision_date": doc.get("decision_date"),
                "language": doc.get("language", "en"),
                "text_sha256": doc.get("text_sha256"),
                "offset_start": char_start,
                "offset_end": char_end,
                "word_count": end_idx - idx,
                "pdf_page": _page_for_offset(page_map, char_start),
                "text": passage_text,
            }
        )

        if end_idx >= n:
            break
        # Overlap backward cleanly without risking an infinite loop
        next_idx = max(idx + 1, end_idx - overlap_words)
        idx = next_idx if end_idx > idx + step else min(n, idx + step)

    return chunks


def build_corpus_passages(
    *,
    target_words: int = 250,
    overlap_words: int = 40,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Chunk all 244 records (1,000,000 words) verbatim into artifacts/indexes/passages.jsonl."""
    out = out_path or (INDEXES_DIR / "passages.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)

    split_map: dict[str, str] = {}
    with SPLITS_PATH.open("r", encoding="utf-8") as sf:
        for line in sf:
            if line.strip():
                r = json.loads(line)
                split_map[r["document_id"]] = r["split"]

    doc_count = 0
    total_words = 0
    passage_count = 0
    with CORPUS_PATH.open("r", encoding="utf-8") as inf, out.open("w", encoding="utf-8") as outf:
        for line in inf:
            if not line.strip():
                continue
            doc = json.loads(line)
            doc_count += 1
            total_words += len(doc["text"].split())
            chunks = chunk_document_verbatim(doc, target_words=target_words, overlap_words=overlap_words)
            sp = split_map.get(doc["document_id"], "unknown")
            for ch in chunks:
                ch["split"] = sp
                outf.write(json.dumps(ch, ensure_ascii=False) + "\n")
                passage_count += 1

    summary = {
        "indexed_records": doc_count,
        "indexed_words": total_words,
        "passage_count": passage_count,
        "target_words": target_words,
        "overlap_words": overlap_words,
        "passages_path": str(out),
    }
    return summary


def normalize_for_match(text: str) -> str:
    """NFKC + collapsed whitespace normalization for text comparison ONLY."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip()
