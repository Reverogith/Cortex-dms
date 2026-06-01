"""
documents.py – CRUD-Logik für Dokumente.

Kapselt alle Datenbankoperationen rund um das Document-Modell.
Physische Dateioperationen delegiert dieser Service an os_integration.py.
"""

import mimetypes
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import Document
from app.services.os_integration import (
    compute_sha256,
    build_stored_path,
    save_file,
    delete_file,
)


def find_duplicate(db: Session, owner_id: int, file_hash: str) -> Document | None:
    """Gibt ein vorhandenes Dokument zurück, wenn Hash + Owner übereinstimmen."""
    return (
        db.query(Document)
        .filter(Document.owner_id == owner_id, Document.file_hash == file_hash)
        .first()
    )


def create_document(
    db: Session,
    owner_id: int,
    filename: str,
    data: bytes,
    mime_type: "str | None" = None,
) -> "tuple[Document, bool]":
    """
    Speichert ein Dokument.

    Gibt (document, created) zurück:
      - created=True  → neu gespeichert
      - created=False → Duplikat, bestehendes Dokument zurückgegeben
    """
    file_hash = compute_sha256(data)

    # Duplikat-Check
    existing = find_duplicate(db, owner_id, file_hash)
    if existing:
        return existing, False

    # Dateiendung bestimmen
    suffix = Path(filename).suffix  # z. B. ".pdf"
    if not suffix and mime_type:
        ext = mimetypes.guess_extension(mime_type) or ".bin"
        suffix = ext

    # Physisch speichern
    dest = build_stored_path(owner_id, file_hash, suffix)
    save_file(data, dest)

    # Effektiven MIME-Type ermitteln
    if not mime_type:
        guessed, _ = mimetypes.guess_type(filename)
        mime_type = guessed or "application/octet-stream"

    # DB-Eintrag anlegen
    doc = Document(
        owner_id=owner_id,
        original_filename=filename,
        stored_path=str(dest),
        mime_type=mime_type,
        file_hash=file_hash,
        size_bytes=len(data),
        status="ready",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc, True


def list_documents(db: Session, owner_id: int) -> list[Document]:
    """Gibt alle Dokumente eines Nutzers zurück, neueste zuerst."""
    return (
        db.query(Document)
        .filter(Document.owner_id == owner_id)
        .order_by(Document.created_at.desc())
        .all()
    )


def get_document(db: Session, owner_id: int, doc_id: int) -> Document | None:
    """Gibt ein einzelnes Dokument zurück – nur wenn es dem Nutzer gehört."""
    return (
        db.query(Document)
        .filter(Document.id == doc_id, Document.owner_id == owner_id)
        .first()
    )


def delete_document(db: Session, owner_id: int, doc_id: int) -> bool:
    """
    Löscht Dokument aus DB und Dateisystem.
    Gibt True zurück wenn gelöscht, False wenn nicht gefunden.
    """
    doc = get_document(db, owner_id, doc_id)
    if not doc:
        return False
    delete_file(doc.stored_path)
    db.delete(doc)
    db.commit()
    return True
