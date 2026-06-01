"""
batch.py – Endpunkte für Mehrfach-Upload und WebSocket-Fortschritts-Streaming.

Ablauf:
  1. POST /api/upload/batch   → startet Job, gibt job_id zurück
  2. WS  /api/upload/ws/{id} → streamt JSON-Events bis Job fertig
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.db.models import User
from app.services import batch_upload, job_store

router = APIRouter(prefix="/api/upload", tags=["batch-upload"])

# Erlaubte MIME-Typen (Upload-Whitelist)
ALLOWED_MIME_PREFIXES = (
    "text/",
    "image/",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument",
    "application/vnd.ms-",
    "application/msword",
    "application/vnd.oasis",
    "application/json",
    "application/xml",
)

MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB pro Datei


def _is_allowed(mime_type: str) -> bool:
    mt = mime_type.lower()
    return any(mt.startswith(p) for p in ALLOWED_MIME_PREFIXES)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class BatchStartResponse(BaseModel):
    job_id: str
    total_files: int
    skipped: int  # abgelehnte Dateien (falscher Typ / zu groß)


# ---------------------------------------------------------------------------
# Endpunkte
# ---------------------------------------------------------------------------

@router.post("/batch", response_model=BatchStartResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_batch_upload(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Nimmt mehrere Dateien entgegen (Ordner-Upload vom Browser oder API),
    startet einen Hintergrund-Job und gibt die job_id zurück.

    Fortschritt über WS /api/upload/ws/{job_id} verfolgen.
    """
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Keine Dateien übergeben.",
        )

    accepted: list[tuple[str, bytes, str]] = []
    skipped = 0

    for upload in files:
        data = await upload.read()
        mime = upload.content_type or "application/octet-stream"
        name = upload.filename or "unknown"

        if len(data) == 0:
            skipped += 1
            continue
        if len(data) > MAX_FILE_SIZE:
            skipped += 1
            continue
        if not _is_allowed(mime):
            skipped += 1
            continue

        accepted.append((name, data, mime))

    if not accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Keine verwertbaren Dateien. {skipped} Datei(en) übersprungen.",
        )

    job = job_store.create_job(total_files=len(accepted))

    # Hintergrund-Task starten
    asyncio.create_task(
        batch_upload.process_batch(job, accepted, current_user.id)
    )

    return BatchStartResponse(
        job_id=job.job_id,
        total_files=len(accepted),
        skipped=skipped,
    )


@router.websocket("/ws/{job_id}")
async def upload_progress_ws(
    websocket: WebSocket,
    job_id: str,
):
    """
    WebSocket-Endpunkt: Streamt Fortschritts-Events für einen Batch-Job.
    Sendet JSON-Events bis das "done"-Event eintrifft, dann wird die
    Verbindung sauber geschlossen.

    Authentifizierung: Token als Query-Parameter `token=<bearer>`.
    (Standard-WebSocket-API sendet keine Authorization-Header.)
    """
    # Token-Auth über Query-Parameter
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Token fehlt.")
        return

    from app.services.auth import decode_token
    from app.db.database import SessionLocal
    from app.db.models import User
    from jose import JWTError
    try:
        payload = decode_token(token)
        username = payload.get("sub")
        if not username:
            raise ValueError("Kein Sub-Claim")
        db = SessionLocal()
        user = db.query(User).filter(User.username == username).first()
        db.close()
        if not user:
            raise ValueError("User nicht gefunden")
    except (JWTError, ValueError) as e:
        await websocket.close(code=4001, reason=f"Ungültiger Token: {e}")
        return

    job = job_store.get_job(job_id)
    if not job:
        await websocket.close(code=4004, reason="Job nicht gefunden.")
        return

    await websocket.accept()

    try:
        while True:
            try:
                event = await asyncio.wait_for(job.queue.get(), timeout=60.0)
                await websocket.send_text(json.dumps(event, ensure_ascii=False))

                if event.get("type") == "done":
                    break

            except asyncio.TimeoutError:
                # Heartbeat senden damit die Verbindung nicht abbricht
                await websocket.send_text(json.dumps({"type": "heartbeat"}))

    except WebSocketDisconnect:
        pass
    finally:
        # Job nach Abschluss aufräumen (kurze Verzögerung für nachträgliche Verbindungen)
        await asyncio.sleep(30)
        job_store.remove_job(job_id)
