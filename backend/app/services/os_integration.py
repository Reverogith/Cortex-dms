"""
os_integration.py – gekapselte Datei- und OS-Operationen.

Alle physischen Dateizugriffe laufen durch dieses Modul, damit ein
späterer Desktop-Client (z. B. Tauri) ohne Umbau des restlichen Backends
nachgerüstet werden kann.
"""

import hashlib
import shutil
from pathlib import Path

from app.config import settings


def get_storage_root() -> Path:
    root = Path(settings.storage_path) / "files"
    root.mkdir(parents=True, exist_ok=True)
    return root


def compute_sha256(data: bytes) -> str:
    """Gibt den SHA-256-Hash der übergebenen Bytes als Hex-String zurück."""
    return hashlib.sha256(data).hexdigest()


def build_stored_path(owner_id: int, file_hash: str, extension: str) -> Path:
    """
    Berechnet den Zielpfad für eine Datei (ohne Tags, für Upload vor Tagging).
    Schema: storage/files/<owner_id>/<file_hash>.<ext>
    """
    ext = extension.lstrip(".")
    owner_dir = get_storage_root() / str(owner_id)
    owner_dir.mkdir(parents=True, exist_ok=True)
    return owner_dir / f"{file_hash}.{ext}"


def build_stored_path_with_tags(
    owner_id: int,
    tag1: str,
    tag2: str,
    file_hash: str,
    extension: str,
) -> Path:
    """
    Berechnet den Zielpfad nach dem Tag-Schema (ab Schritt 4).
    Schema: storage/files/<owner_id>/<tag1>/<tag2>/<file_hash>.<ext>

    Tag-Namen werden bereinigt (Leerzeichen → Unterstriche, Kleinbuchstaben),
    damit Ordnernamen dateisystemsicher sind.
    """
    def sanitize(name: str) -> str:
        return name.strip().lower().replace(" ", "_").replace("/", "_").replace("\\", "_")

    ext = extension.lstrip(".")
    dest = (
        get_storage_root()
        / str(owner_id)
        / sanitize(tag1)
        / sanitize(tag2)
        / f"{file_hash}.{ext}"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def save_file(data: bytes, dest: Path) -> None:
    """Schreibt Bytes an den Zielpfad (überschreibt nicht, wenn schon vorhanden)."""
    if not dest.exists():
        dest.write_bytes(data)


def delete_file(path: str) -> None:
    """Löscht eine Datei; ignoriert fehlende Dateien."""
    p = Path(path)
    if p.exists():
        p.unlink()


def move_file(src: str, dest: Path) -> None:
    """Verschiebt eine Datei (für späteres Umtaggen)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(src, dest)


def get_file_bytes(path: str) -> bytes:
    """Liest eine Datei und gibt ihre Bytes zurück."""
    return Path(path).read_bytes()
