"""
ollama_client.py – HTTP-Client für den lokalen Ollama-Daemon.

Kein externer API-Call: alle Requests gehen an localhost:11434.
"""

from __future__ import annotations

import json
from typing import AsyncGenerator

import httpx

from app.config import settings

BASE_URL = settings.ollama_base_url


def _client() -> httpx.Client:
    return httpx.Client(base_url=BASE_URL, timeout=settings.ollama_timeout)


def _async_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=BASE_URL, timeout=settings.ollama_timeout)


# ---------------------------------------------------------------------------
# Modell-Verwaltung
# ---------------------------------------------------------------------------

def list_local_models() -> list[dict]:
    """Gibt alle lokal vorhandenen Ollama-Modelle zurück."""
    try:
        with _client() as c:
            resp = c.get("/api/tags")
            resp.raise_for_status()
            return resp.json().get("models", [])
    except httpx.ConnectError:
        return []
    except Exception:
        return []


def is_model_available(model_name: str) -> bool:
    """Prüft ob ein Modell lokal in Ollama vorhanden ist."""
    models = list_local_models()
    return any(m.get("name", "").startswith(model_name) for m in models)


def is_ollama_running() -> bool:
    """Prüft ob der Ollama-Daemon erreichbar ist."""
    try:
        with _client() as c:
            c.get("/api/tags").raise_for_status()
            return True
    except Exception:
        return False


async def pull_model_stream(model_name: str) -> AsyncGenerator[str, None]:
    """
    Startet einen Ollama-Pull und streamt den Fortschritt als
    Server-Sent-Events (eine JSON-Zeile pro Event).
    """
    async with _async_client() as c:
        async with c.stream(
            "POST", "/api/pull", json={"name": model_name}
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line.strip():
                    yield line + "\n"


# ---------------------------------------------------------------------------
# Inferenz
# ---------------------------------------------------------------------------

def generate(model: str, prompt: str, system: str = "") -> str:
    """Synchroner Text-Aufruf (für kurze Prompts wie Tag-Vorschläge)."""
    payload: dict = {"model": model, "prompt": prompt, "stream": False}
    if system:
        payload["system"] = system
    with _client() as c:
        resp = c.post("/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json().get("response", "")


def embed(model: str, text: str) -> list[float]:
    """Erzeugt einen Embedding-Vektor für den gegebenen Text."""
    with _client() as c:
        resp = c.post("/api/embeddings", json={"model": model, "prompt": text})
        resp.raise_for_status()
        return resp.json().get("embedding", [])
