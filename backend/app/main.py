from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.database import init_db
from app.api import auth as auth_router
from app.api import documents as documents_router
from app.api import tags as tags_router
from app.api import system as system_router
from app.api import search as search_router
from app.api import batch as batch_router

app = FastAPI(
    title="Cortex DMS",
    description="Lokales, KI-gestütztes Dokumenten-Management-System",
    version="0.1.0",
)

# CORS für lokale Entwicklung (React Dev-Server auf :3000 / :5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
app.include_router(auth_router.router)
app.include_router(documents_router.router)
app.include_router(tags_router.router)
app.include_router(system_router.router)
app.include_router(search_router.router)
app.include_router(batch_router.router)


# ---------------------------------------------------------------------------
# Health-Check
# ---------------------------------------------------------------------------
@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok"}
