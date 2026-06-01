"""
batch_upload.py – Verarbeitet mehrere Dateien als Hintergrund-Job
und sendet Fortschritts-Events in die Job-Queue.
"""

from __future__ import annotations

import asyncio
import logging

from app.db.database import SessionLocal
from app.services import documents as doc_service
from app.services.ingestion import run_ingestion
from app.services.job_store import UploadJob, remove_job

logger = logging.getLogger(__name__)


async def process_batch(
    job: UploadJob,
    files: list[tuple[str, bytes, str]],  # (filename, data, mime_type)
    owner_id: int,
) -> None:
    """
    Verarbeitet jede Datei sequenziell und schickt Events in job.queue.
    Läuft als asyncio-Task (nicht als ThreadPool), daher werden
    synchrone DB-Calls via run_in_executor ausgelagert.
    """
    loop = asyncio.get_event_loop()
    success = 0
    duplicates = 0
    errors = 0

    for idx, (filename, data, mime_type) in enumerate(files):
        # Progress-Event (vor der Verarbeitung)
        await job.queue.put({
            "type": "progress",
            "current": idx + 1,
            "total": job.total,
            "filename": filename,
        })

        try:
            # Synchrone DB-Operationen in Thread-Pool ausführen
            doc, created = await loop.run_in_executor(
                None,
                _upload_one,
                owner_id, filename, data, mime_type,
            )

            if created:
                # Ingestion ebenfalls asynchron starten
                await loop.run_in_executor(None, run_ingestion, doc.id)
                success += 1
                await job.queue.put({
                    "type": "file_done",
                    "filename": filename,
                    "doc_id": doc.id,
                    "duplicate": False,
                })
            else:
                duplicates += 1
                await job.queue.put({
                    "type": "file_done",
                    "filename": filename,
                    "doc_id": doc.id,
                    "duplicate": True,
                })

        except Exception as e:
            errors += 1
            logger.error(f"Batch-Upload Fehler bei '{filename}': {e}", exc_info=True)
            await job.queue.put({
                "type": "file_error",
                "filename": filename,
                "error": str(e),
            })

    # Abschluss-Event
    await job.queue.put({
        "type": "done",
        "total": job.total,
        "success": success,
        "duplicates": duplicates,
        "errors": errors,
    })
    job.done = True


def _upload_one(
    owner_id: int,
    filename: str,
    data: bytes,
    mime_type: str,
):
    """Synchroner DB-Aufruf (läuft im Thread-Pool)."""
    db = SessionLocal()
    try:
        return doc_service.create_document(
            db=db,
            owner_id=owner_id,
            filename=filename,
            data=data,
            mime_type=mime_type,
        )
    finally:
        db.close()
