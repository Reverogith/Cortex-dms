from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.db.models import User
from app.services import search as search_service

router = APIRouter(prefix="/api/search", tags=["search"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class TagInfo(BaseModel):
    id: int
    name: str
    color: str | None
    slot: int


class SearchResult(BaseModel):
    document_id: int
    filename: str
    score: float
    snippet: str
    tags: list[TagInfo] = []


# ---------------------------------------------------------------------------
# Endpunkt
# ---------------------------------------------------------------------------

@router.get("", response_model=list[SearchResult])
def search(
    q: str = Query(..., min_length=1, description="Suchanfrage"),
    mode: str = Query(
        default="hybrid",
        pattern="^(hybrid|keyword|semantic)$",
        description="Suchmodus: hybrid | keyword | semantic",
    ),
    tag1: str | None = Query(default=None, description="Filter: Tag Slot 1"),
    tag2: str | None = Query(default=None, description="Filter: Tag Slot 2"),
    top_k: int = Query(default=20, ge=1, le=100, description="Maximale Treffer"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Hybride Volltextsuche.

    - **hybrid** (Standard): FTS5 + Cosinus, kombiniert via Reciprocal Rank Fusion
    - **keyword**: Nur FTS5 BM25-Volltext
    - **semantic**: Nur Cosinus-Ähnlichkeit über Embedding-Index

    Optionale Tag-Filter schränken die Ergebnisse weiter ein.
    """
    raw_results = search_service.search(
        db=db,
        query=q,
        owner_id=current_user.id,
        mode=mode,
        tag1=tag1,
        tag2=tag2,
        top_k=top_k,
    )

    # Tags pro Dokument nachladen
    from sqlalchemy import text
    results = []
    for r in raw_results:
        tag_rows = db.execute(
            text("""
                SELECT t.id, t.name, t.color, dt.slot
                FROM document_tags dt
                JOIN tags t ON t.id = dt.tag_id
                WHERE dt.document_id = :did
                ORDER BY dt.slot
            """),
            {"did": r["document_id"]},
        ).fetchall()

        tags = [
            TagInfo(id=row.id, name=row.name, color=row.color, slot=row.slot)
            for row in tag_rows
        ]

        results.append(
            SearchResult(
                document_id=r["document_id"],
                filename=r["filename"],
                score=r["score"],
                snippet=r["snippet"],
                tags=tags,
            )
        )

    return results
