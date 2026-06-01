from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.db.models import User
from app.services import tags as tag_service

router = APIRouter(prefix="/api/tags", tags=["tags"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class TagResponse(BaseModel):
    id: int
    name: str
    color: str | None

    model_config = {"from_attributes": True}


class TagCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


# ---------------------------------------------------------------------------
# Endpunkte
# ---------------------------------------------------------------------------

@router.get("", response_model=list[TagResponse])
def list_tags(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Gibt alle verfügbaren Tags zurück."""
    return tag_service.list_tags(db)


@router.post("", response_model=TagResponse, status_code=status.HTTP_201_CREATED)
def create_tag(
    body: TagCreateRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Legt einen neuen Tag an. Bei doppeltem Namen → 409."""
    tag, created = tag_service.create_tag(db, name=body.name, color=body.color)
    if not created:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tag '{body.name}' existiert bereits.",
        )
    return tag


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(
    tag_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Löscht einen Tag (nur wenn er keinem Dokument zugewiesen ist)."""
    from app.db.models import DocumentTag
    in_use = db.query(DocumentTag).filter(DocumentTag.tag_id == tag_id).first()
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tag ist noch Dokumenten zugewiesen und kann nicht gelöscht werden.",
        )
    if not tag_service.delete_tag(db, tag_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tag nicht gefunden.")
