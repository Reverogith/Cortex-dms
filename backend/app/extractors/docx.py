"""Extraktor für Word-Dokumente (.docx) via python-docx."""

from __future__ import annotations

import io


def extract(data: bytes, **_) -> str:
    try:
        from docx import Document
        doc = Document(io.BytesIO(data))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        # Tabellen ebenfalls extrahieren
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        return "\n\n".join(paragraphs).strip()
    except Exception as e:
        return f"[DOCX-Extraktion fehlgeschlagen: {e}]"
