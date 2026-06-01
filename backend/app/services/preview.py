"""
preview.py – Datei-Vorschau-Logik.

Zwei Zweige:
  - Direkt anzeigbar (PDF, Bilder, Text): Datei wird direkt gestreamt.
  - Office-Dateien (docx, xlsx, pptx): LibreOffice headless → PDF → Cache → Stream.

Cache: storage/previews/<file_hash>.pdf
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

# MIME-Typen, die Browser direkt inline anzeigen können (kein Konvertierung nötig)
INLINE_MIME_PREFIXES = ("image/", "text/")
INLINE_MIME_EXACT = frozenset({"application/pdf", "application/json"})

# MIME-Typen, die LibreOffice konvertieren kann
OFFICE_MIME_TYPES = frozenset({
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.ms-powerpoint",
    "application/vnd.oasis.opendocument.text",
    "application/vnd.oasis.opendocument.spreadsheet",
    "application/vnd.oasis.opendocument.presentation",
})


def is_directly_previewable(mime_type: str) -> bool:
    mt = mime_type.lower()
    return any(mt.startswith(p) for p in INLINE_MIME_PREFIXES) or mt in INLINE_MIME_EXACT


def is_office_type(mime_type: str) -> bool:
    return mime_type.lower() in OFFICE_MIME_TYPES


def find_libreoffice() -> str | None:
    """
    Sucht den LibreOffice-Executable-Pfad.
    Gibt None zurück wenn LibreOffice nicht gefunden.
    """
    # Bekannte Pfade (Windows / Linux / macOS)
    candidates = [
        "soffice",                                          # Linux/macOS PATH
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/usr/bin/soffice",
        "/usr/local/bin/soffice",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ]
    for candidate in candidates:
        found = shutil.which(candidate) or (Path(candidate).exists() and candidate)
        if found:
            return str(found)
    return None


def get_preview_cache_path(file_hash: str) -> Path:
    """Gibt den Cache-Pfad für eine konvertierte Vorschau zurück."""
    previews_dir = Path(settings.storage_path) / "previews"
    previews_dir.mkdir(parents=True, exist_ok=True)
    return previews_dir / f"{file_hash}.pdf"


def is_preview_cached(file_hash: str) -> bool:
    return get_preview_cache_path(file_hash).exists()


def convert_to_pdf(source_path: str, file_hash: str) -> Path | None:
    """
    Konvertiert eine Office-Datei via LibreOffice headless nach PDF.
    Gibt den Cache-Pfad zurück oder None bei Fehler / fehlendem LibreOffice.
    """
    cached = get_preview_cache_path(file_hash)
    if cached.exists():
        return cached

    soffice = find_libreoffice()
    if not soffice:
        logger.warning("LibreOffice nicht gefunden – Office-Vorschau nicht verfügbar.")
        return None

    # LibreOffice in ein temporäres Verzeichnis konvertieren lassen
    with tempfile.TemporaryDirectory() as tmp_dir:
        try:
            result = subprocess.run(
                [
                    soffice,
                    "--headless",
                    "--norestore",
                    "--convert-to", "pdf",
                    "--outdir", tmp_dir,
                    source_path,
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode != 0:
                logger.error(
                    f"LibreOffice Fehler (returncode {result.returncode}): {result.stderr[:300]}"
                )
                return None

            # Ausgabe-Datei suchen (LibreOffice benennt sie nach der Eingabe-Datei)
            pdf_files = list(Path(tmp_dir).glob("*.pdf"))
            if not pdf_files:
                logger.error("LibreOffice hat keine PDF-Datei erzeugt.")
                return None

            # In Cache verschieben
            shutil.move(str(pdf_files[0]), str(cached))
            logger.info(f"Preview gecacht: {cached}")
            return cached

        except subprocess.TimeoutExpired:
            logger.error("LibreOffice Timeout nach 120s.")
            return None
        except Exception as e:
            logger.error(f"LibreOffice Exception: {e}")
            return None


class PreviewResult:
    def __init__(
        self,
        path: str,
        media_type: str,
        filename: str,
        available: bool = True,
        error: str = "",
    ):
        self.path = path
        self.media_type = media_type
        self.filename = filename
        self.available = available
        self.error = error


def get_preview(stored_path: str, mime_type: str, original_filename: str, file_hash: str) -> PreviewResult:
    """
    Hauptfunktion: Gibt ein PreviewResult zurück.

    - Direkt anzeigbar → Originaldatei
    - Office → LibreOffice-Konvertierung → PDF
    - Sonst → available=False mit Fehlermeldung
    """
    if is_directly_previewable(mime_type):
        return PreviewResult(
            path=stored_path,
            media_type=mime_type,
            filename=original_filename,
        )

    if is_office_type(mime_type):
        # Aus Cache laden oder konvertieren
        pdf_path = convert_to_pdf(stored_path, file_hash)
        if pdf_path:
            return PreviewResult(
                path=str(pdf_path),
                media_type="application/pdf",
                filename=Path(original_filename).stem + ".pdf",
            )
        # LibreOffice nicht verfügbar
        soffice = find_libreoffice()
        if not soffice:
            return PreviewResult(
                path="", media_type="", filename="",
                available=False,
                error=(
                    "LibreOffice ist nicht installiert. "
                    "Bitte LibreOffice installieren für Office-Vorschauen. "
                    "Download: https://www.libreoffice.org/download/"
                ),
            )
        return PreviewResult(
            path="", media_type="", filename="",
            available=False,
            error="Konvertierung fehlgeschlagen. Bitte Server-Logs prüfen.",
        )

    return PreviewResult(
        path="", media_type="", filename="",
        available=False,
        error=f"Vorschau für Dateityp '{mime_type}' wird nicht unterstützt.",
    )
