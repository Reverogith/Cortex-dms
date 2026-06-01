"""Extraktor für PDF-Dateien via pypdf."""

from __future__ import annotations

import io


def extract(data: bytes, **_) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for page in reader.pages:
            text = page.extract_text() or ""
            pages.append(text)
        return "\n\n".join(pages).strip()
    except Exception as e:
        return f"[PDF-Extraktion fehlgeschlagen: {e}]"
