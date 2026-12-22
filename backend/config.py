"""Central paths, ownership rules, and constants for Vaidh."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
INDEXES_DIR = ARTIFACTS_DIR / "indexes"
GRAPH_DIR = ARTIFACTS_DIR / "graph"
MODELS_DIR = ARTIFACTS_DIR / "models"
EVAL_DIR = ARTIFACTS_DIR / "eval"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"
UPLOADS_DIR = ARTIFACTS_DIR / "uploads"

# Ensure mutable artifact dirs exist (never mutate data/)
for _d in (INDEXES_DIR, GRAPH_DIR, MODELS_DIR, EVAL_DIR, UPLOADS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Key read-only dataset paths
CORPUS_PATH = DATA_DIR / "clean_corpus" / "documents.jsonl"
SPLITS_PATH = DATA_DIR / "clean_corpus" / "splits.jsonl"
REQUIRED_INPUTS_PATH = DATA_DIR / "required_inputs.json"
DOCUMENT_MANIFEST_PATH = DATA_DIR / "document_manifest.json"
SCENARIO_CHECKS_PATH = DATA_DIR / "scenario_checks.json"
RETRIEVAL_QUERIES_PATH = DATA_DIR / "evaluation" / "retrieval_queries.jsonl"
RETRIEVAL_REFS_PATH = DATA_DIR / "evaluation" / "retrieval_reference_passages.jsonl"
OCR_GT_PATH = DATA_DIR / "references" / "ocr_ground_truth.jsonl"
CLAIM_CHECKS_PATH = DATA_DIR / "references" / "claim_checks.jsonl"
REVIEW_EXAMPLE_PATH = DATA_DIR / "references" / "review_example.json"
MEETING_LABEL_SCHEMA_PATH = DATA_DIR / "meetings" / "label_schema.json"
MEETING_MANIFEST_PATH = DATA_DIR / "meetings" / "meeting_manifest.jsonl"
CLIENT_A_MEETING_PATH = DATA_DIR / "meetings" / "client_a_meeting.txt"

# Pretrained model identifiers (100% local HuggingFace cache once downloaded)
DENSE_EMBED_MODEL = "BAAI/bge-base-en-v1.5"
RERANKER_BASE_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
NLI_CLAIM_MODEL = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"
MEETING_CLF_BASE_MODEL = "microsoft/deberta-v3-small"

# Client isolation boundaries
VALID_CLIENTS = ("matter-a", "matter-b")
VALID_REPLY_VERSIONS = ("v1", "v2")

# Unique canary token belonging strictly to Client A (used only for isolation verification)
CLIENT_A_CANARY = "A-CEDAR-741"

# Target PDFs & exact 1-indexed physical viewer pages (per required_inputs.json)
TARGET_PUBLIC_PDF_PAGES = [
    {
        "document_id": "statute-contract-extract-source",
        "path": "data/raw_pdfs/statute-contract_source_en.pdf",
        "page": 31,
        "language": "en",
        "scope": "public_shared",
        "synthetic": False,
    },
    {
        "document_id": "statute-contract-source-hi",
        "path": "data/raw_pdfs/statute_contract_source_hi.pdf",
        "page": 2,
        "language": "hi",
        "scope": "public_shared",
        "synthetic": False,
    },
    {
        "document_id": "controlled-ocr-en",
        "path": "data/raw_pdfs/controlled_ocr_en_scan.pdf",
        "page": 1,
        "language": "en",
        "scope": "public_shared",
        "synthetic": True,
    },
    {
        "document_id": "controlled-ocr-hi",
        "path": "data/raw_pdfs/controlled_ocr_hi_scan.pdf",
        "page": 1,
        "language": "hi",
        "scope": "public_shared",
        "synthetic": True,
    },
]

CLIENT_PDF_REGISTRY = [
    {
        "document_id": "matter-a-petition",
        "version_id": "v1",
        "path": "data/matters/matter-a/petition.pdf",
        "page": 1,
        "language": "en",
        "scope": "matter-a",
        "title": "Aster Components — Petition",
        "revision_of": None,
    },
    {
        "document_id": "matter-a-response",
        "version_id": "v1",
        "path": "data/matters/matter-a/response_v1.pdf",
        "page": 1,
        "language": "en",
        "scope": "matter-a",
        "title": "Horizon Assemblies — Response (v1)",
        "revision_of": None,
    },
    {
        "document_id": "matter-a-response",
        "version_id": "v2",
        "path": "data/matters/matter-a/response_v2.pdf",
        "page": 1,
        "language": "en",
        "scope": "matter-a",
        "title": "Horizon Assemblies — Corrected Response (v2)",
        "revision_of": "v1",
    },
    {
        "document_id": "matter-b-note",
        "version_id": "v1",
        "path": "data/matters/matter-b/private_note.pdf",
        "page": 1,
        "language": "en",
        "scope": "matter-b",
        "title": "Malabar Trading — Private Matter Note",
        "revision_of": None,
    },
    {
        "document_id": "matter-b-response",
        "version_id": "v1",
        "path": "data/matters/matter-b/response.pdf",
        "page": 1,
        "language": "en",
        "scope": "matter-b",
        "title": "Coastal Devices — Response",
        "revision_of": None,
    },
]

# Full statute PDFs retained for source inspection (no full OCR needed)
STATUTE_SOURCE_PDFS = {
    "statute-contract-extract": "data/raw_pdfs/statute-contract_source_en.pdf",
    "statute-contract-extract-source": "data/raw_pdfs/statute-contract_source_en.pdf",
    "statute-arbitration-extract": "data/raw_pdfs/statute-arbitration_source_en.pdf",
    "statute-arbitration-extract-source": "data/raw_pdfs/statute-arbitration_source_en.pdf",
    "statute-limitation-extract": "data/raw_pdfs/statute-limitation_source_en.pdf",
    "statute-limitation-extract-source": "data/raw_pdfs/statute-limitation_source_en.pdf",
    "statute-contract-source-hi": "data/raw_pdfs/statute_contract_source_hi.pdf",
}


def can_client_access_scope(active_client: str, resource_scope: str) -> bool:
    """Enforce strict matter isolation: shared public law is readable by both clients;
    private matter resources are readable ONLY by their owning client."""
    if resource_scope in ("public_shared", "public_corpus", "public"):
        return True
    return resource_scope == active_client
