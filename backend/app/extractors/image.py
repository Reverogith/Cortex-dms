"""
Extraktor für Bilder/Scans via Ollama Vision-Modell.
Fallback: leerer String wenn Ollama nicht verfügbar.
"""

from __future__ import annotations

import base64


def extract(data: bytes, mime_type: str = "image/jpeg", **_) -> str:
    """
    Sendet das Bild als Base64 an das konfigurierte Vision-Modell
    und gibt die Beschreibung/OCR-Text zurück.
    """
    try:
        from app.services import ollama_client as ollama
        from app.services.hardware import get_hardware_info
        from app.config import MODEL_TIERS, settings

        if not ollama.is_ollama_running():
            return "[Vision-Extraktion übersprungen: Ollama nicht erreichbar]"

        tier = get_hardware_info().tier
        vision_model = settings.model_vision_override or MODEL_TIERS[tier]["vision"]

        if not ollama.is_model_available(vision_model):
            return f"[Vision-Modell '{vision_model}' nicht lokal verfügbar]"

        b64 = base64.b64encode(data).decode()
        import httpx
        from app.config import settings as cfg
        with httpx.Client(base_url=cfg.ollama_base_url, timeout=cfg.ollama_timeout) as c:
            resp = c.post("/api/generate", json={
                "model": vision_model,
                "prompt": (
                    "Beschreibe den Inhalt dieses Bildes detailliert. "
                    "Falls Text sichtbar ist, gib ihn vollständig wieder (OCR)."
                ),
                "images": [b64],
                "stream": False,
            })
            resp.raise_for_status()
            return resp.json().get("response", "")
    except Exception as e:
        return f"[Bild-Extraktion fehlgeschlagen: {e}]"
