from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_admin_user, get_current_user
from app.db.database import get_db
from app.db.models import Document, DocumentTag, Tag, User
from app.services import documents as doc_service
from app.services import tags as tag_service
from app.services import preview as preview_service
from app.services import auto_tag as auto_tag_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class TagSlot(BaseModel):
    id: int
    name: str
    color: str | None
    slot: int

    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    id: int
    original_filename: str
    mime_type: str
    file_hash: str
    size_bytes: int
    page_count: int | None
    status: str
    created_at: datetime
    indexed_at: datetime | None = None
    tags: list[TagSlot] = []

    model_config = {"from_attributes": True}


class SetTagsRequest(BaseModel):
    tag1_id: int
    tag2_id: int


class LocationResponse(BaseModel):
    id: int
    original_filename: str
    stored_path: str
    file_hash: str


# ---------------------------------------------------------------------------
# Hilfsfunktion: Tags eines Dokuments laden
# ---------------------------------------------------------------------------

def _load_tags(db: Session, doc_id: int) -> list[TagSlot]:
    rows = (
        db.query(DocumentTag, Tag)
        .join(Tag, DocumentTag.tag_id == Tag.id)
        .filter(DocumentTag.document_id == doc_id)
        .order_by(DocumentTag.slot)
        .all()
    )
    return [
        TagSlot(id=tag.id, name=tag.name, color=tag.color, slot=dt.slot)
        for dt, tag in rows
    ]


def _doc_to_response(db: Session, doc: Document) -> DocumentResponse:
    data = DocumentResponse.model_validate(doc)
    data.tags = _load_tags(db, doc.id)
    return data


# ---------------------------------------------------------------------------
# Endpunkte
# ---------------------------------------------------------------------------

@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Lädt eine einzelne Datei hoch.
    Bei Duplikat (gleicher SHA-256 + Owner) → 200.
    Tags müssen danach separat via PUT /{id}/tags gesetzt werden.
    """
    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Leere Datei.")

    doc, created = doc_service.create_document(
        db=db,
        owner_id=current_user.id,
        filename=file.filename or "unknown",
        data=data,
        mime_type=file.content_type,
    )

    # Ingestion im Hintergrund starten (nur für neue Dokumente)
    if created:
        from app.services.ingestion import run_ingestion
        background_tasks.add_task(run_ingestion, doc.id)

    from fastapi.responses import JSONResponse
    from fastapi.encoders import jsonable_encoder

    response_data = jsonable_encoder(_doc_to_response(db, doc))
    return JSONResponse(
        content=response_data,
        status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    tag1: str | None = Query(default=None, description="Nach Tag-Slot-1-Name filtern"),
    tag2: str | None = Query(default=None, description="Nach Tag-Slot-2-Name filtern"),
    limit: int = Query(default=50, ge=1, le=500, description="Max. Ergebnisse"),
    offset: int = Query(default=0, ge=0, description="Überspringen der ersten N Dokumente"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Gibt alle Dokumente des eingeloggten Nutzers zurück.
    Optional nach tag1 und/oder tag2 filtern.
    """
    query = db.query(Document).filter(Document.owner_id == current_user.id)

    if tag1:
        query = (
            query
            .join(DocumentTag, DocumentTag.document_id == Document.id)
            .join(Tag, Tag.id == DocumentTag.tag_id)
            .filter(DocumentTag.slot == 1, Tag.name == tag1)
        )
    if tag2:
        # Separater Join nötig wenn tag1 bereits gejoint wurde
        alias_dt = DocumentTag.__table__.alias("dt2")
        alias_t = Tag.__table__.alias("t2")
        query = (
            query
            .join(alias_dt, alias_dt.c.document_id == Document.id)
            .join(alias_t, alias_t.c.id == alias_dt.c.tag_id)
            .filter(alias_dt.c.slot == 2, alias_t.c.name == tag2)
        )

    docs = query.order_by(Document.created_at.desc()).offset(offset).limit(limit).all()
    return [_doc_to_response(db, d) for d in docs]


@router.put("/{doc_id}/tags", response_model=DocumentResponse)
def set_document_tags(
    doc_id: int,
    body: SetTagsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Setzt beide Tag-Slots (Pflicht). Verschiebt die Datei in
    storage/files/<owner_id>/<tag1>/<tag2>/<hash>.<ext>.
    Kann erneut aufgerufen werden, um Tags zu ändern (Umtaggen).
    """
    if body.tag1_id == body.tag2_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tag 1 und Tag 2 müssen verschieden sein.",
        )

    doc = doc_service.get_document(db, current_user.id, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")

    try:
        doc = tag_service.set_document_tags(db, doc, body.tag1_id, body.tag2_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    return _doc_to_response(db, doc)


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Gibt Metadaten eines einzelnen Dokuments zurück."""
    doc = doc_service.get_document(db, current_user.id, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")
    return _doc_to_response(db, doc)


@router.get("/{doc_id}/preview")
def preview_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Liefert die Datei zur Inline-Anzeige im Browser.

    - PDF, Bilder, Text → direkt gestreamt
    - Office (docx, xlsx, pptx, odt …) → LibreOffice headless → PDF (gecacht)
    - Unbekannte Typen → 415

    Die Konvertierung läuft synchron beim ersten Aufruf und wird danach
    aus dem Cache unter `storage/previews/<hash>.pdf` serviert.
    """
    doc = doc_service.get_document(db, current_user.id, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")

    if not Path(doc.stored_path).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Datei physisch nicht gefunden. Bitte Administrator kontaktieren.",
        )

    result = preview_service.get_preview(
        stored_path=doc.stored_path,
        mime_type=doc.mime_type,
        original_filename=doc.original_filename,
        file_hash=doc.file_hash,
    )

    if not result.available:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=result.error,
        )

    return FileResponse(
        path=result.path,
        media_type=result.media_type,
        filename=result.filename,
        headers={"Content-Disposition": f'inline; filename="{result.filename}"'},
    )


@router.get("/{doc_id}/preview/status")
def preview_status(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Gibt zurück ob eine Preview-Datei bereits im Cache liegt.
    Nützlich für UIs, die vor dem ersten Laden den Status abfragen.
    """
    doc = doc_service.get_document(db, current_user.id, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")

    if preview_service.is_directly_previewable(doc.mime_type):
        return {"cached": True, "type": "direct", "mime_type": doc.mime_type}

    if preview_service.is_office_type(doc.mime_type):
        cached = preview_service.is_preview_cached(doc.file_hash)
        libreoffice_available = preview_service.find_libreoffice() is not None
        return {
            "cached": cached,
            "type": "office_pdf",
            "mime_type": doc.mime_type,
            "libreoffice_available": libreoffice_available,
        }

    return {"cached": False, "type": "unsupported", "mime_type": doc.mime_type}


@router.get("/{doc_id}/download")
def download_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Gibt die Original-Datei als Datei-Download zurück."""
    doc = doc_service.get_document(db, current_user.id, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")
    return FileResponse(
        path=doc.stored_path,
        filename=doc.original_filename,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{doc.original_filename}"'},
    )


@router.get("/{doc_id}/location", response_model=LocationResponse)
def get_document_location(
    doc_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    """
    Gibt den physischen Speicherpfad als Text zurück.
    Nur für Admins. Öffnet keine Datei im Betriebssystem.
    """
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")
    return LocationResponse(
        id=doc.id,
        original_filename=doc.original_filename,
        stored_path=doc.stored_path,
        file_hash=doc.file_hash,
    )


@router.post("/{doc_id}/suggest-tags")
def suggest_tags(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Lässt das LLM zwei Tag-Vorschläge für das Dokument generieren.
    Legt fehlende Tags automatisch an.
    Der Nutzer bestätigt / überschreibt über PUT /{id}/tags.

    Gibt zurück: {tag1_id, tag1_name, tag2_id, tag2_name}
    """
    doc = doc_service.get_document(db, current_user.id, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")

    if not doc.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Dokument hat noch keinen extrahierten Text. Bitte warten bis Status 'ready'.",
        )

    suggestions = auto_tag_service.suggest_tags(db, doc)
    if not suggestions:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Auto-Tagging nicht verfügbar. Mögliche Ursachen: "
                "Ollama nicht gestartet, LLM-Modell nicht lokal vorhanden."
            ),
        )

    # Tags anlegen falls nicht vorhanden
    tag1_id, tag2_id = auto_tag_service.apply_suggested_tags(
        db, doc, suggestions["tag1"], suggestions["tag2"]
    )

    t1 = tag_service.get_tag(db, tag1_id)
    t2 = tag_service.get_tag(db, tag2_id)

    return {
        "tag1_id": tag1_id,
        "tag1_name": t1.name if t1 else suggestions["tag1"],
        "tag2_id": tag2_id,
        "tag2_name": t2.name if t2 else suggestions["tag2"],
        "hint": "Bestätige mit PUT /api/documents/{id}/tags oder überschreibe die Vorschläge.",
    }


@router.post("/{doc_id}/reindex", status_code=status.HTTP_202_ACCEPTED)
def reindex_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Startet die Ingestion-Pipeline für ein Dokument erneut.
    Nützlich nach einem Modell-Wechsel oder wenn die Erstindexierung fehlschlug.
    """
    doc = doc_service.get_document(db, current_user.id, doc_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")

    # Status zurücksetzen damit die UI den Fortschritt sieht
    doc.status = "uploaded"
    doc.indexed_at = None
    db.commit()

    from app.services.ingestion import run_ingestion
    background_tasks.add_task(run_ingestion, doc.id)

    return {"detail": f"Re-Indexierung für Dokument {doc_id} gestartet.", "doc_id": doc_id}


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Löscht ein Dokument aus DB und Dateisystem."""
    deleted = doc_service.delete_document(db, current_user.id, doc_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dokument nicht gefunden.")
