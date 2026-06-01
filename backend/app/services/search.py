"""
search.py – Hybride Suche über FTS5 (Keyword) und Vektor-Index (Semantisch).

Modi:
  keyword  → nur FTS5
  semantic → nur Cosinus-Ähnlichkeit
  hybrid   → Reciprocal Rank Fusion (RRF) beider Ergebnislisten
"""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services import vector_store

# RRF-Konstante (empfohlener Wert: 60)
RRF_K = 60


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _build_snippet(content: str, query: str, length: int = 200) -> str:
    """Extrahiert einen relevanten Ausschnitt rund um den ersten Treffer."""
    if not content:
        return ""
    lower_content = content.lower()
    lower_query = query.lower()

    # Ersten Treffer eines Query-Worts suchen
    for word in lower_query.split():
        pos = lower_content.find(word)
        if pos != -1:
            start = max(0, pos - length // 2)
            end = min(len(content), start + length)
            snippet = content[start:end].strip()
            if start > 0:
                snippet = "…" + snippet
            if end < len(content):
                snippet = snippet + "…"
            return snippet

    return content[:length].strip() + ("…" if len(content) > length else "")


def _sanitize_fts_query(query: str) -> str:
    """Bereitet einen FTS5-Suchausdruck vor (verhindert Syntax-Fehler)."""
    # Sonderzeichen entfernen, die FTS5 stören könnten
    cleaned = re.sub(r'[^\w\s]', ' ', query)
    words = cleaned.split()
    if not words:
        return '""'
    # Einzelne Wörter mit OR verknüpfen (breitere Treffer)
    return " OR ".join(words)


# ---------------------------------------------------------------------------
# Keyword-Suche (FTS5)
# ---------------------------------------------------------------------------

def keyword_search(
    db: Session,
    query: str,
    owner_id: int,
    tag1: str | None = None,
    tag2: str | None = None,
    limit: int = 20,
) -> list[dict]:
    """
    FTS5-Volltextsuche über Dateiname und extrahierten Text.
    Gibt eine Liste von {document_id, score, snippet} zurück.
    """
    fts_query = _sanitize_fts_query(query)

    sql = """
        SELECT
            d.id          AS document_id,
            d.original_filename AS filename,
            d.extracted_text    AS content,
            bm25(documents_fts) AS bm25_score
        FROM documents_fts
        JOIN documents d ON d.id = documents_fts.document_id
        WHERE documents_fts MATCH :q
          AND d.owner_id = :owner_id
    """
    params: dict = {"q": fts_query, "owner_id": owner_id}

    if tag1 or tag2:
        sql += """
          AND d.id IN (
              SELECT dt.document_id
              FROM document_tags dt
              JOIN tags t ON t.id = dt.tag_id
              WHERE (:tag1 IS NULL OR (dt.slot = 1 AND t.name = :tag1))
                 OR (:tag2 IS NULL OR (dt.slot = 2 AND t.name = :tag2))
              GROUP BY dt.document_id
              HAVING COUNT(*) >= :tag_count
          )
        """
        params["tag1"] = tag1
        params["tag2"] = tag2
        params["tag_count"] = (1 if tag1 is None or tag2 is None else 2)

    sql += " ORDER BY bm25_score LIMIT :limit"
    params["limit"] = limit

    try:
        rows = db.execute(text(sql), params).fetchall()
    except Exception:
        return []

    results = []
    for row in rows:
        results.append({
            "document_id": row.document_id,
            "filename": row.filename,
            "score": abs(float(row.bm25_score)),  # bm25 ist negativ in SQLite FTS5
            "snippet": _build_snippet(row.content or "", query),
        })
    return results


# ---------------------------------------------------------------------------
# Semantische Suche
# ---------------------------------------------------------------------------

def semantic_search(
    db: Session,
    query: str,
    owner_id: int,
    tag1: str | None = None,
    tag2: str | None = None,
    top_k: int = 20,
) -> list[dict]:
    """
    Cosinus-Ähnlichkeitssuche über den Embedding-Index.
    Gibt eine Liste von {document_id, score, snippet} zurück.
    """
    from app.config import MODEL_TIERS, settings
    from app.services import ollama_client as ollama
    from app.services.hardware import get_hardware_info

    if not ollama.is_ollama_running():
        return []

    tier = get_hardware_info().tier
    embed_model = settings.model_embedding_override or MODEL_TIERS[tier]["embedding"]

    if not ollama.is_model_available(embed_model):
        return []

    try:
        query_vec = ollama.embed(embed_model, query)
    except Exception:
        return []

    raw = vector_store.similarity_search(db, query_vec, top_k=top_k * 3, owner_id=owner_id)

    # Tag-Filter nachträglich anwenden
    if tag1 or tag2:
        filtered_ids = _get_tagged_doc_ids(db, owner_id, tag1, tag2)
        raw = [r for r in raw if r["document_id"] in filtered_ids]

    # Pro Dokument nur den besten Chunk behalten
    seen: dict[int, dict] = {}
    for r in raw:
        did = r["document_id"]
        if did not in seen or r["score"] > seen[did]["score"]:
            seen[did] = r

    # Dateinamen nachladen
    results = []
    for did, r in seen.items():
        row = db.execute(
            text("SELECT original_filename, extracted_text FROM documents WHERE id = :id"),
            {"id": did},
        ).first()
        if row:
            results.append({
                "document_id": did,
                "filename": row.original_filename,
                "score": r["score"],
                "snippet": _build_snippet(row.extracted_text or r["chunk_text"], query),
            })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]


def _get_tagged_doc_ids(
    db: Session, owner_id: int, tag1: str | None, tag2: str | None
) -> set[int]:
    """Gibt IDs der Dokumente zurück, die die gesuchten Tags haben."""
    conditions = ["d.owner_id = :owner_id"]
    params: dict = {"owner_id": owner_id}

    if tag1:
        conditions.append(
            "d.id IN (SELECT dt.document_id FROM document_tags dt "
            "JOIN tags t ON t.id = dt.tag_id WHERE dt.slot = 1 AND t.name = :tag1)"
        )
        params["tag1"] = tag1
    if tag2:
        conditions.append(
            "d.id IN (SELECT dt.document_id FROM document_tags dt "
            "JOIN tags t ON t.id = dt.tag_id WHERE dt.slot = 2 AND t.name = :tag2)"
        )
        params["tag2"] = tag2

    sql = "SELECT id FROM documents WHERE " + " AND ".join(conditions)
    rows = db.execute(text(sql), params).fetchall()
    return {r.id for r in rows}


# ---------------------------------------------------------------------------
# Hybride Suche (Reciprocal Rank Fusion)
# ---------------------------------------------------------------------------

def hybrid_search(
    db: Session,
    query: str,
    owner_id: int,
    tag1: str | None = None,
    tag2: str | None = None,
    top_k: int = 20,
) -> list[dict]:
    """
    Kombiniert Keyword- und Semantik-Ergebnisse via Reciprocal Rank Fusion.
    RRF-Score: sum(1 / (k + rank)) für jede Ergebnisliste.
    """
    kw_results = keyword_search(db, query, owner_id, tag1, tag2, limit=top_k)
    sem_results = semantic_search(db, query, owner_id, tag1, tag2, top_k=top_k)

    rrf_scores: dict[int, float] = {}
    meta: dict[int, dict] = {}

    for rank, r in enumerate(kw_results):
        did = r["document_id"]
        rrf_scores[did] = rrf_scores.get(did, 0) + 1 / (RRF_K + rank + 1)
        meta[did] = r

    for rank, r in enumerate(sem_results):
        did = r["document_id"]
        rrf_scores[did] = rrf_scores.get(did, 0) + 1 / (RRF_K + rank + 1)
        if did not in meta:
            meta[did] = r

    ranked = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)

    results = []
    for did, score in ranked[:top_k]:
        entry = meta[did].copy()
        entry["score"] = round(score, 6)
        results.append(entry)
    return results


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def search(
    db: Session,
    query: str,
    owner_id: int,
    mode: str = "hybrid",
    tag1: str | None = None,
    tag2: str | None = None,
    top_k: int = 20,
) -> list[dict]:
    """Leitet an den passenden Such-Modus weiter."""
    if mode == "keyword":
        return keyword_search(db, query, owner_id, tag1, tag2, limit=top_k)
    if mode == "semantic":
        return semantic_search(db, query, owner_id, tag1, tag2, top_k=top_k)
    return hybrid_search(db, query, owner_id, tag1, tag2, top_k=top_k)
