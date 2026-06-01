"""
vector_store.py – SQLite-basierter Vektor-Index mit numpy Cosinus-Ähnlichkeit.

Speichert Embedding-Vektoren als JSON in der `embeddings`-Tabelle.
Für die Zielgröße (bis ~10.000 Chunks) ist In-Memory-Suche ausreichend.
"""

from __future__ import annotations

import json

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session


def upsert_chunks(
    db: Session,
    document_id: int,
    chunks: list[str],
    vectors: list[list[float]],
) -> None:
    """Speichert oder aktualisiert alle Chunks eines Dokuments."""
    # Alte Chunks des Dokuments entfernen
    db.execute(
        text("DELETE FROM embeddings WHERE document_id = :did"),
        {"did": document_id},
    )
    for idx, (chunk, vector) in enumerate(zip(chunks, vectors)):
        db.execute(
            text("""
                INSERT INTO embeddings (document_id, chunk_index, chunk_text, vector_json)
                VALUES (:did, :idx, :chunk, :vec)
            """),
            {
                "did": document_id,
                "idx": idx,
                "chunk": chunk,
                "vec": json.dumps(vector),
            },
        )
    db.commit()


def delete_document_vectors(db: Session, document_id: int) -> None:
    """Entfernt alle Embeddings eines Dokuments."""
    db.execute(
        text("DELETE FROM embeddings WHERE document_id = :did"),
        {"did": document_id},
    )
    db.commit()


def similarity_search(
    db: Session,
    query_vector: list[float],
    top_k: int = 10,
    owner_id: int | None = None,
) -> list[dict]:
    """
    Führt eine Cosinus-Ähnlichkeitssuche durch.
    Gibt eine Liste von Dicts zurück: {document_id, chunk_index, chunk_text, score}
    Optional auf owner_id gefiltert (via JOIN auf documents).
    """
    if owner_id is not None:
        rows = db.execute(
            text("""
                SELECT e.document_id, e.chunk_index, e.chunk_text, e.vector_json
                FROM embeddings e
                JOIN documents d ON d.id = e.document_id
                WHERE d.owner_id = :owner_id
            """),
            {"owner_id": owner_id},
        ).fetchall()
    else:
        rows = db.execute(
            text("SELECT document_id, chunk_index, chunk_text, vector_json FROM embeddings")
        ).fetchall()

    if not rows:
        return []

    q = np.array(query_vector, dtype=np.float32)
    q_norm = np.linalg.norm(q)
    if q_norm == 0:
        return []

    results = []
    for row in rows:
        vec = np.array(json.loads(row.vector_json), dtype=np.float32)
        v_norm = np.linalg.norm(vec)
        if v_norm == 0:
            continue
        score = float(np.dot(q, vec) / (q_norm * v_norm))
        results.append({
            "document_id": row.document_id,
            "chunk_index": row.chunk_index,
            "chunk_text": row.chunk_text,
            "score": score,
        })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]
