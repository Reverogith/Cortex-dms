"""
ingestion.py – Orchestriert die komplette Ingestion-Pipeline für ein Dokument.

Ablauf:
  1. Text extrahieren (je MIME-Typ)
  2. Text in Chunks aufteilen (512–1024 Wörter, 10% Overlap)
  3. Embeddings pro Chunk via Ollama
  4. Embeddings in SQLite-Vektor-Store speichern
  5. Volltext in FTS5 ablegen
  6. Dokument-Status auf 'ready' (oder 'error') setzen
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import MODEL_TIERS, settings
from app.db.database import SessionLocal
from app.db.models import Document
from app.extractors import extract_text
from app.services import ollama_client as ollama
from app.services import vector_store
from app.services.hardware import get_hardware_info

logger = logging.getLogger(__name__)

# Chunk-Größe in Wörtern
CHUNK_SIZE = 512
CHUNK_OVERLAP = 50  # Wörter Überlapp


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def chunk_text(text_content: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Teilt Text in überlappende Wort-Chunks auf."""
    words = text_content.split()
    if not words:
        return []
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start += chunk_size - overlap
    return chunks


# ---------------------------------------------------------------------------
# FTS5
# ---------------------------------------------------------------------------

def _update_fts(db: Session, document_id: int, filename: str, content: str) -> None:
    """Aktualisiert den FTS5-Index für ein Dokument."""
    db.execute(
        text("DELETE FROM documents_fts WHERE document_id = :did"),
        {"did": document_id},
    )
    db.execute(
        text("INSERT INTO documents_fts (document_id, filename, content) VALUES (:did, :fn, :ct)"),
        {"did": document_id, "fn": filename, "ct": content},
    )
    db.commit()


# ---------------------------------------------------------------------------
# Haupt-Pipeline
# ---------------------------------------------------------------------------

def run_ingestion(document_id: int) -> None:
    """
    Führt die vollständige Ingestion für ein Dokument durch.
    Wird als BackgroundTask aufgerufen – öffnet eine eigene DB-Session.
    """
    db: Session = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            logger.error(f"Ingestion: Dokument {document_id} nicht gefunden.")
            return

        # Status → processing
        doc.status = "processing"
        db.commit()

        # 1. Text extrahieren
        file_bytes = Path(doc.stored_path).read_bytes()
        extracted = extract_text(file_bytes, doc.mime_type, doc.original_filename)

        if not extracted.strip():
            logger.warning(f"Ingestion: Kein Text aus Dokument {document_id} extrahiert.")
            doc.extracted_text = ""
            doc.status = "ready"
            doc.indexed_at = datetime.now(timezone.utc)
            db.commit()
            return

        # 2. Volltext in DB + FTS5
        doc.extracted_text = extracted
        _update_fts(db, document_id, doc.original_filename, extracted)

        # 3. Chunking
        chunks = chunk_text(extracted)
        logger.info(f"Ingestion: Dokument {document_id} → {len(chunks)} Chunk(s).")

        # 4. Embeddings (nur wenn Ollama läuft)
        if ollama.is_ollama_running():
            tier = get_hardware_info().tier
            embed_model = settings.model_embedding_override or MODEL_TIERS[tier]["embedding"]

            if ollama.is_model_available(embed_model):
                vectors = []
                for chunk in chunks:
                    try:
                        vec = ollama.embed(embed_model, chunk)
                        vectors.append(vec)
                    except Exception as e:
                        logger.warning(f"Embedding fehlgeschlagen für Chunk: {e}")
                        vectors.append([])

                # Nur Chunks mit gültigem Vektor speichern
                valid = [(c, v) for c, v in zip(chunks, vectors) if v]
                if valid:
                    valid_chunks, valid_vectors = zip(*valid)
                    vector_store.upsert_chunks(db, document_id, list(valid_chunks), list(valid_vectors))
                    logger.info(f"Ingestion: {len(valid_chunks)} Embeddings gespeichert.")
            else:
                logger.warning(
                    f"Ingestion: Embedding-Modell '{embed_model}' nicht verfügbar. "
                    "Nur FTS5-Index erstellt."
                )
        else:
            logger.info("Ingestion: Ollama nicht verfügbar – nur FTS5-Index erstellt.")

        # 5. Status → ready
        doc.status = "ready"
        doc.indexed_at = datetime.now(timezone.utc)
        db.commit()
        logger.info(f"Ingestion: Dokument {document_id} abgeschlossen.")

    except Exception as e:
        logger.error(f"Ingestion: Fehler bei Dokument {document_id}: {e}", exc_info=True)
        try:
            doc = db.query(Document).filter(Document.id == document_id).first()
            if doc:
                doc.status = "error"
                db.commit()
        except Exception:
            pass
    finally:
        db.close()
