"""FastAPI application entry point for Vaidh.

Single-command launch:
    .venv\\Scripts\\uvicorn backend.main:app --host 127.0.0.1 --port 8000
Serves REST API under /api/* and compiled React SPA from frontend/dist.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import FRONTEND_DIST_DIR
from backend.routers import system

app = FastAPI(
    title="Vaidh — Local Legal AI Workbench",
    version="1.0.0",
    description="IIT Kanpur Exploration Lab — Applied AI Developer Assignment",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "vaidh"}


app.include_router(system.router, prefix="/api/system", tags=["system"])

# Optional routers registered as each phase is implemented:
for _mod_name, _prefix, _tag in [
    ("documents", "/api/documents", "documents"),
    ("search", "/api/search", "search"),
    ("review", "/api/review", "review"),
]:
    try:
        _mod = __import__(f"backend.routers.{_mod_name}", fromlist=["router"])
        app.include_router(_mod.router, prefix=_prefix, tags=[_tag])
    except ModuleNotFoundError:
        pass


# Static SPA serving (frontend/dist)
if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount(
        "/assets",
        StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")),
        name="assets",
    )


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail=f"API route not found: /{full_path}")
    dist_root = FRONTEND_DIST_DIR.resolve()
    candidate = (dist_root / full_path).resolve()
    if full_path and candidate.is_relative_to(dist_root) and candidate.is_file():
        return FileResponse(str(candidate))
    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    return {
        "message": "Vaidh backend is running. Build the React frontend with `cd frontend && npm run build`."
    }
