"""FastAPI routes for Task 1: documents, OCR/native extraction, NER, duplicates, and source viewer."""

from __future__ import annotations

import difflib
import json
import re
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile

from backend.config import CORPUS_PATH, ROOT_DIR, can_client_access_scope
from backend.pipelines.task1_ingest import (
    delete_uploaded_document,
    extract_and_annotate_target,
    extract_uploaded_document,
    list_accessible_documents,
    list_uploaded_documents,
    render_page_png_base64,
    save_and_process_upload,
)
from backend.state import STATE

router = APIRouter()

# In-memory cache of corpus docs for fast offset lookup in SourceInspector
_CORPUS_CACHE: dict[str, dict[str, Any]] | None = None


def _get_corpus_doc(document_id: str) -> dict[str, Any] | None:
    global _CORPUS_CACHE
    if _CORPUS_CACHE is None:
        _CORPUS_CACHE = {}
        with CORPUS_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    _CORPUS_CACHE[d["document_id"]] = d
    return _CORPUS_CACHE.get(document_id)


@router.get("/list")
def get_documents_list() -> dict[str, Any]:
    st = STATE.snapshot()
    return list_accessible_documents(st["active_client"], st["active_reply_version"])


@router.get("/extract")
def extract_document(
    document_id: str = Query(...),
    version_id: str = Query("v1"),
    include_image: bool = Query(True),
) -> dict[str, Any]:
    st = STATE.snapshot()
    try:
        res = extract_and_annotate_target(
            document_id=document_id,
            version_id=version_id,
            active_client=st["active_client"],
            active_reply_version=st["active_reply_version"],
            include_image=include_image,
        )
        STATE.record_audit(
            "document_extract",
            "allowed",
            f"Extracted {document_id} ({version_id})",
            resource=f"{document_id}@{version_id}",
        )
        return res
    except PermissionError as exc:
        STATE.record_audit(
            "access_blocked",
            "blocked",
            f"Blocked extract of {document_id} ({version_id}) under {st['active_client']}",
            resource=f"{document_id}@{version_id}",
            detail=str(exc),
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        try:
            detail = json.loads(str(exc))
        except Exception:
            detail = str(exc)
        raise HTTPException(status_code=422, detail=detail) from exc


@router.get("/uploads")
def get_uploaded_documents() -> dict[str, Any]:
    st = STATE.snapshot()
    return list_uploaded_documents(st["active_client"])


@router.get("/uploads/{upload_id}/extract")
def extract_upload(
    upload_id: str,
    page: int = Query(1, ge=1),
    include_image: bool = Query(False),
) -> dict[str, Any]:
    st = STATE.snapshot()
    try:
        res = extract_uploaded_document(
            upload_id,
            active_client=st["active_client"],
            page=page,
            include_image=include_image,
        )
        STATE.record_audit(
            "source_read",
            "allowed",
            f"Opened uploaded PDF {res['title']} (p.{page})",
            resource=upload_id,
        )
        return res
    except PermissionError as exc:
        STATE.record_audit(
            "access_blocked",
            "blocked",
            f"Blocked read of uploaded PDF {upload_id}",
            resource=upload_id,
            detail=str(exc),
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        try:
            detail = json.loads(str(exc))
        except Exception:
            detail = str(exc)
        raise HTTPException(status_code=422, detail=detail) from exc


@router.delete("/uploads/{upload_id}")
def delete_upload(upload_id: str) -> dict[str, Any]:
    st = STATE.snapshot()
    try:
        res = delete_uploaded_document(upload_id, active_client=st["active_client"])
        STATE.record_audit(
            "upload_delete",
            "info",
            f"Removed uploaded file {res['original_filename']}",
            resource=upload_id,
        )
        return res
    except PermissionError as exc:
        STATE.record_audit(
            "access_blocked",
            "blocked",
            f"Blocked delete of uploaded PDF {upload_id}",
            resource=upload_id,
            detail=str(exc),
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/source")
def get_source_view(
    kind: str = Query(..., description="pdf | corpus | transcript"),
    document_id: str = Query(...),
    version_id: str = Query("v1"),
    page: int | None = Query(None),
    offset_start: int | None = Query(None),
    offset_end: int | None = Query(None),
) -> dict[str, Any]:
    st = STATE.snapshot()
    active_client = st["active_client"]
    active_reply_version = st["active_reply_version"]

    if kind == "pdf":
        try:
            res = extract_and_annotate_target(
                document_id=document_id,
                version_id=version_id,
                active_client=active_client,
                active_reply_version=active_reply_version,
                include_image=True,
            )
            STATE.record_audit(
                "source_read",
                "allowed",
                f"Opened PDF source {res['document_id']} ({res['version_id']}, p.{res['page']})",
                resource=f"{res['document_id']}@{res['version_id']}",
            )
            return {
                "kind": "pdf",
                "document_id": res["document_id"],
                "version_id": res["version_id"],
                "title": res["title"],
                "scope": res["scope"],
                "page": res["page"],
                "total_pages": res["total_pages"],
                "text": res["text"],
                "offset_start": offset_start,
                "offset_end": offset_end,
                "page_image_base64": res["page_image_base64"],
                "superseded_by": res["superseded_by"],
                "superseded_message": res["superseded_message"],
                "extraction_method": res["extraction_method"],
            }
        except PermissionError as exc:
            STATE.record_audit(
                "access_blocked",
                "blocked",
                f"Blocked PDF source read: {document_id} ({version_id})",
                resource=f"{document_id}@{version_id}",
                detail=str(exc),
            )
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    if kind == "corpus":
        doc = _get_corpus_doc(document_id)
        if doc is None:
            raise HTTPException(status_code=404, detail=f"Corpus document not found: {document_id}")
        img_b64 = None
        total_pages = None
        target_page = page
        # Statutory extracts retain their physical PDF source page for inspection
        if doc.get("document_type") == "statutory_extract" and target_page:
            from backend.config import STATUTE_SOURCE_PDFS

            rel = STATUTE_SOURCE_PDFS.get(document_id)
            if rel and (ROOT_DIR / rel).exists():
                img_b64, total_pages = render_page_png_base64(ROOT_DIR / rel, target_page)
        return {
            "kind": "corpus",
            "document_id": doc["document_id"],
            "version_id": doc.get("text_sha256", "")[:10],
            "title": doc.get("title") or doc["document_id"],
            "scope": "public_shared",
            "page": target_page,
            "total_pages": total_pages,
            "text": doc["text"],
            "offset_start": offset_start,
            "offset_end": offset_end,
            "page_image_base64": img_b64,
            "superseded_by": None,
            "superseded_message": None,
            "extraction_method": f"corpus_{doc.get('document_type', 'record')}",
        }

    if kind == "transcript":
        # Client A meeting transcript is strictly private to Client A!
        if document_id in ("client_a_meeting", "meeting-client-a", "client_a_meeting.txt"):
            if not can_client_access_scope(active_client, "matter-a"):
                STATE.record_audit(
                    "access_blocked",
                    "blocked",
                    "Blocked cross-client read of Client A meeting transcript",
                    resource="client_a_meeting.txt",
                    detail=f"Active workspace is {active_client}; scope is matter-a.",
                )
                raise HTTPException(
                    status_code=403,
                    detail="Access denied: Client A's meeting transcript is private to matter-a.",
                )
            STATE.record_audit(
                "source_read",
                "allowed",
                "Opened Client A meeting transcript",
                resource="client_a_meeting.txt",
            )
            path = ROOT_DIR / "data" / "meetings" / "client_a_meeting.txt"
            return {
                "kind": "transcript",
                "document_id": "client_a_meeting",
                "version_id": "public_eval_private_a",
                "title": "Client A Meeting Transcript (private to Matter A)",
                "scope": "matter-a",
                "text": path.read_text(encoding="utf-8"),
                "offset_start": offset_start,
                "offset_end": offset_end,
                "page_image_base64": None,
                "superseded_by": None,
                "superseded_message": None,
                "extraction_method": "plain_text_transcript",
            }
        raise HTTPException(status_code=403, detail="Only active client's meeting transcript is accessible here.")

    if kind == "upload":
        try:
            res = extract_uploaded_document(
                document_id,
                active_client=active_client,
                page=page or 1,
                include_image=True,
            )
            STATE.record_audit(
                "source_read",
                "allowed",
                f"Opened uploaded PDF {res['title']} (p.{res['page']})",
                resource=document_id,
            )
            return {
                **res,
                "offset_start": offset_start,
                "offset_end": offset_end,
            }
        except PermissionError as exc:
            STATE.record_audit(
                "access_blocked",
                "blocked",
                f"Blocked read of uploaded PDF {document_id}",
                resource=document_id,
                detail=str(exc),
            )
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    raise HTTPException(status_code=400, detail=f"Unknown source kind: {kind}")


@router.get("/diff")
def diff_document_versions(
    document_id: str = Query("matter-a-response"),
    from_version: str = Query("v1"),
    to_version: str = Query("v2"),
) -> dict[str, Any]:
    """Compute a live word-level diff directly from extracted PDF text for two versions."""
    st = STATE.snapshot()
    try:
        a = extract_and_annotate_target(
            document_id=document_id,
            version_id=from_version,
            active_client=st["active_client"],
            active_reply_version=st["active_reply_version"],
            include_image=False,
        )
        b = extract_and_annotate_target(
            document_id=document_id,
            version_id=to_version,
            active_client=st["active_client"],
            active_reply_version=st["active_reply_version"],
            include_image=False,
        )
    except PermissionError as exc:
        STATE.record_audit(
            "access_blocked",
            "blocked",
            f"Blocked version diff of {document_id} ({from_version} vs {to_version})",
            resource=f"{document_id}",
            detail=str(exc),
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    tok_re = re.compile(r"\s+|[^\s]+")
    a_tokens = tok_re.findall(a["text"])
    b_tokens = tok_re.findall(b["text"])
    matcher = difflib.SequenceMatcher(a=a_tokens, b=b_tokens, autojunk=False)

    segments: list[dict[str, str]] = []
    changes: list[dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        old_s = "".join(a_tokens[i1:i2])
        new_s = "".join(b_tokens[j1:j2])
        if tag == "equal":
            segments.append({"op": "equal", "old": old_s, "new": new_s})
        else:
            segments.append({"op": tag, "old": old_s, "new": new_s})
            if old_s.strip() or new_s.strip():
                changes.append(
                    {
                        "op": tag,
                        "old": old_s.strip(),
                        "new": new_s.strip(),
                        "old_char_start": len("".join(a_tokens[:i1])),
                        "old_char_end": len("".join(a_tokens[:i2])),
                        "new_char_start": len("".join(b_tokens[:j1])),
                        "new_char_end": len("".join(b_tokens[:j2])),
                    }
                )

    STATE.record_audit(
        "version_diff",
        "allowed",
        f"Compared {document_id} {from_version} vs {to_version} ({len(changes)} change(s))",
        resource=f"{document_id}@{from_version}..{to_version}",
    )
    return {
        "document_id": document_id,
        "from_version": from_version,
        "to_version": to_version,
        "from_title": a.get("title"),
        "to_title": b.get("title"),
        "from_sha256": a.get("file_sha256") or a.get("text_sha256"),
        "to_sha256": b.get("file_sha256") or b.get("text_sha256"),
        "from_page": a.get("page", 1),
        "to_page": b.get("page", 1),
        "change_count": len(changes),
        "changes": changes,
        "segments": segments,
    }


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    language: str = Form("en"),
) -> dict[str, Any]:
    st = STATE.snapshot()
    content = await file.read()
    try:
        res = save_and_process_upload(
            filename=file.filename or "upload.pdf",
            content=content,
            language=language,
            active_client=st["active_client"],
        )
        is_dup = bool(res.get("is_duplicate"))
        STATE.record_audit(
            "upload_duplicate" if is_dup else "upload_pdf",
            "warning" if is_dup else "allowed",
            f"{'Duplicate detected' if is_dup else 'Uploaded & processed'} {file.filename or 'upload.pdf'}",
            resource=file.filename or "upload.pdf",
            detail=res.get("decision"),
        )
        return res
    except ValueError as exc:
        STATE.record_audit(
            "upload_error",
            "warning",
            f"Rejected upload {file.filename or 'upload.pdf'}",
            resource=file.filename or "upload.pdf",
            detail=str(exc),
        )
        try:
            detail = json.loads(str(exc))
        except Exception:
            detail = {"failed_step": "task1_ingest.upload", "message": str(exc)}
        raise HTTPException(status_code=422, detail=detail) from exc
