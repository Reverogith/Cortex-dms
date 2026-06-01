"""
Dispatcher: wählt anhand des MIME-Types den passenden Extraktor.
"""

from __future__ import annotations


def extract_text(data: bytes, mime_type: str, filename: str = "") -> str:
    """
    Gibt den extrahierten Text zurück.
    Unbekannte Typen → leerer String.
    """
    mt = mime_type.lower()

    if mt == "application/pdf":
        from app.extractors import pdf
        return pdf.extract(data)

    if mt in (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    ):
        from app.extractors import docx
        return docx.extract(data)

    if mt in (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.ms-powerpoint",
    ):
        from app.extractors import pptx
        return pptx.extract(data)

    if mt in (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-excel",
    ):
        from app.extractors import xlsx
        return xlsx.extract(data)

    if mt.startswith("text/") or mt in ("application/json", "application/xml"):
        from app.extractors import text
        return text.extract(data)

    if mt.startswith("image/"):
        from app.extractors import image
        return image.extract(data, mime_type=mime_type)

    # Fallback: versuche als UTF-8 Text
    try:
        return data.decode("utf-8", errors="replace")[:10_000]
    except Exception:
        return ""
