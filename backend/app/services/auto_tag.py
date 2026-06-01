"""
auto_tag.py – LLM-basierte Tag-Vorschläge für Dokumente.

Das LLM bekommt einen Auszug des extrahierten Texts und die Liste
der vorhandenen Tags. Es schlägt zwei Tags vor (bestehend oder neu).
Der Nutzer bestätigt/überschreibt die Vorschläge über PUT /tags.
"""

from __future__ import annotations

import json
import logging
import re

from sqlalchemy.orm import Session

from app.config import MODEL_TIERS, settings
from app.db.models import Document
from app.services import ollama_client as ollama
from app.services import tags as tag_service
from app.services.hardware import get_hardware_info

logger = logging.getLogger(__name__)

# Maximale Zeichenanzahl des Texts, der ans LLM gesendet wird
MAX_TEXT_CHARS = 2000

SYSTEM_PROMPT = """\
Du bist ein Dokumenten-Klassifikations-Assistent.
Antworte NUR mit diesem JSON, ohne Erklärungen, ohne Markdown:
{"tag1": "HAUPTKATEGORIE", "tag2": "UNTERKATEGORIE"}

Verwende EXAKT die Schlüssel "tag1" und "tag2".
Beispiel: {"tag1": "Rechnung", "tag2": "2026"}
"""


def suggest_tags(db: Session, doc: Document) -> dict[str, str] | None:
    """
    Schlägt zwei Tags für ein Dokument vor.
    Gibt {"tag1": "Name", "tag2": "Name"} zurück oder None bei Fehler.
    """
    if not doc.extracted_text or not doc.extracted_text.strip():
        logger.warning(f"Auto-Tag: Dokument {doc.id} hat keinen extrahierten Text.")
        return None

    if not ollama.is_ollama_running():
        logger.warning("Auto-Tag: Ollama nicht erreichbar.")
        return None

    tier = get_hardware_info().tier
    llm_model = settings.model_llm_override or MODEL_TIERS[tier]["llm"]

    if not ollama.is_model_available(llm_model):
        logger.warning(f"Auto-Tag: Modell '{llm_model}' nicht lokal verfügbar.")
        return None

    # Vorhandene Tags als Kontext mitgeben
    existing_tags = tag_service.list_tags(db)
    existing_names = [t.name for t in existing_tags]
    existing_hint = (
        f"Vorhandene Tags: {', '.join(existing_names)}" if existing_names else ""
    )

    text_excerpt = doc.extracted_text[:MAX_TEXT_CHARS]
    prompt = (
        f"Dateiname: {doc.original_filename}\n"
        f"{existing_hint}\n\n"
        f"Dokumentinhalt (Auszug):\n{text_excerpt}\n\n"
        "Schlage zwei Tags vor."
    )

    try:
        response = ollama.generate(model=llm_model, prompt=prompt, system=SYSTEM_PROMPT)
        return _parse_tag_response(response)
    except Exception as e:
        logger.error(f"Auto-Tag LLM-Fehler: {e}")
        return None


def _parse_tag_response(response: str) -> dict[str, str] | None:
    """
    Extrahiert zwei Tag-Namen aus der LLM-Antwort.
    Robust gegen abweichende Schlüsselnamen (tag1/tag2, Hauptkategorie/Unterkategorie etc.).
    """
    match = re.search(r'\{[^{}]+\}', response, re.DOTALL)
    if not match:
        logger.warning(f"Auto-Tag: Kein JSON gefunden: {response[:200]}")
        return None
    try:
        data = json.loads(match.group())
    except json.JSONDecodeError as e:
        logger.warning(f"Auto-Tag: JSON-Parse-Fehler: {e} | Antwort: {response[:200]}")
        return None

    values = [str(v).strip() for v in data.values() if str(v).strip()]
    if len(values) < 2:
        logger.warning(f"Auto-Tag: Weniger als 2 Werte im JSON: {data}")
        return None

    return {"tag1": values[0], "tag2": values[1]}


def apply_suggested_tags(
    db: Session,
    doc: Document,
    tag1_name: str,
    tag2_name: str,
) -> tuple[int, int]:
    """
    Legt Tags an (falls nicht vorhanden) und gibt (tag1_id, tag2_id) zurück.
    """
    tag1, _ = tag_service.create_tag(db, name=tag1_name)
    tag2, _ = tag_service.create_tag(db, name=tag2_name)
    return tag1.id, tag2.id
