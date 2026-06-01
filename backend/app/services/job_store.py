"""
job_store.py – In-Memory-Store für Upload-Batch-Jobs.

Jeder Job hat eine asyncio.Queue für Progress-Events, die der
WebSocket-Endpoint abhört. Der Store wird beim Serverstart initialisiert.

Events (als Dict, werden zu JSON serialisiert):
  {"type": "progress",  "current": 3,  "total": 10, "filename": "file.pdf"}
  {"type": "file_done", "filename": "file.pdf", "doc_id": 42, "duplicate": False}
  {"type": "file_error","filename": "file.pdf", "error": "Fehlermeldung"}
  {"type": "done",      "total": 10, "success": 8, "duplicates": 1, "errors": 1}
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field


@dataclass
class UploadJob:
    job_id: str
    total: int
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    done: bool = False


# Globaler Job-Store (dict: job_id → UploadJob)
_jobs: dict[str, UploadJob] = {}


def create_job(total_files: int) -> UploadJob:
    job_id = str(uuid.uuid4())
    job = UploadJob(job_id=job_id, total=total_files)
    _jobs[job_id] = job
    return job


def get_job(job_id: str) -> UploadJob | None:
    return _jobs.get(job_id)


def remove_job(job_id: str) -> None:
    _jobs.pop(job_id, None)
