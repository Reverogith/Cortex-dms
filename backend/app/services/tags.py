"""
tags.py – CRUD-Logik für Tags und Dokument-Tagging.

Beim Setzen beider Tag-Slots wird die Datei physisch in die
tag-basierte Ordnerstruktur verschoben (Tag1/Tag2/).
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import Document, DocumentTag, Tag
from app.services.os_integration import build_stored_path_with_tags, move_file


# ---------------------------------------------------------------------------
# Tag-CRUD
# ---------------------------------------------------------------------------

def list_tags(db: Session) -> list[Tag]:
    return db.query(Tag).order_by(Tag.name).all()


def get_tag(db: Session, tag_id: int) -> Tag | None:
    return db.query(Tag).filter(Tag.id == tag_id).first()


def get_tag_by_name(db: Session, name: str) -> Tag | None:
    return db.query(Tag).filter(Tag.name == name).first()


def create_tag(db: Session, name: str, color: str | None = None) -> tuple[Tag, bool]:
    """Gibt (tag, created) zurück. created=False wenn bereits vorhanden."""
    existing = get_tag_by_name(db, name)
    if existing:
        return existing, False
    tag = Tag(name=name, color=color)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag, True


def delete_tag(db: Session, tag_id: int) -> bool:
    tag = get_tag(db, tag_id)
    if not tag:
        return False
    db.delete(tag)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Dokument-Tagging
# ---------------------------------------------------------------------------

def get_document_tags(db: Session, document_id: int) -> dict[int, Tag]:
    """Gibt {slot: Tag} zurück (slot 1 und/oder 2)."""
    rows = (
        db.query(DocumentTag)
        .filter(DocumentTag.document_id == document_id)
        .all()
    )
    return {row.slot: row.tag for row in rows}


def set_document_tags(
    db: Session,
    doc: Document,
    tag1_id: int,
    tag2_id: int,
) -> Document:
    """
    Setzt beide Tag-Slots eines Dokuments und verschiebt die Datei
    physisch in die tag-basierte Ordnerstruktur.

    Bestehende Tags werden überschrieben; dabei wird die Datei
    ggf. in einen neuen Ordner verschoben.
    """
    tag1 = get_tag(db, tag1_id)
    tag2 = get_tag(db, tag2_id)
    if not tag1:
        raise ValueError(f"Tag mit ID {tag1_id} nicht gefunden.")
    if not tag2:
        raise ValueError(f"Tag mit ID {tag2_id} nicht gefunden.")

    # Alten Pfad merken (vor dem Move)
    old_path = doc.stored_path

    # Neuen Pfad berechnen
    extension = Path(doc.original_filename).suffix
    new_path = build_stored_path_with_tags(
        owner_id=doc.owner_id,
        tag1=tag1.name,
        tag2=tag2.name,
        file_hash=doc.file_hash,
        extension=extension,
    )

    # Datei verschieben (nur wenn sich der Pfad ändert)
    if str(new_path) != old_path:
        move_file(old_path, new_path)
        doc.stored_path = str(new_path)

    # Bestehende DocumentTag-Einträge entfernen und neu setzen
    db.query(DocumentTag).filter(DocumentTag.document_id == doc.id).delete()

    db.add(DocumentTag(document_id=doc.id, tag_id=tag1.id, slot=1))
    db.add(DocumentTag(document_id=doc.id, tag_id=tag2.id, slot=2))

    db.commit()
    db.refresh(doc)
    return doc
