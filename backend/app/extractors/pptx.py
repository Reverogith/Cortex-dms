"""Extraktor für PowerPoint-Präsentationen (.pptx) via python-pptx."""

from __future__ import annotations

import io


def extract(data: bytes, **_) -> str:
    try:
        from pptx import Presentation
        prs = Presentation(io.BytesIO(data))
        slides = []
        for i, slide in enumerate(prs.slides, 1):
            texts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        text = para.text.strip()
                        if text:
                            texts.append(text)
            if texts:
                slides.append(f"[Folie {i}]\n" + "\n".join(texts))
        return "\n\n".join(slides).strip()
    except Exception as e:
        return f"[PPTX-Extraktion fehlgeschlagen: {e}]"
