"""
system.py – Hardware-Info, Modell-Empfehlung, Ollama-Pull, Einstellungen.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_admin_user, get_current_user
from app.config import MODEL_TIERS, VRAM_ESTIMATES, settings
from app.db.database import get_db
from app.db.models import User
from app.services import hardware as hw_service
from app.services import ollama_client as ollama

router = APIRouter(prefix="/api/system", tags=["system"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class HardwareResponse(BaseModel):
    gpu_vendor: str
    gpu_name: str
    vram_total_mb: int
    vram_free_mb: int
    ram_total_mb: int
    ram_available_mb: int
    cpu_cores: int
    cpu_name: str
    tier: str
    warnings: list[str]


class RecommendationResponse(BaseModel):
    tier: str
    llm: str
    embedding: str
    vision: str
    vram_estimate_gb: float
    llm_available: bool
    embedding_available: bool
    vision_available: bool
    ollama_running: bool
    warnings: list[str]


class PullRequest(BaseModel):
    model: str


class SettingsResponse(BaseModel):
    ollama_base_url: str
    model_llm_override: str
    model_embedding_override: str
    model_vision_override: str


class SettingsUpdateRequest(BaseModel):
    model_llm_override: str = ""
    model_embedding_override: str = ""
    model_vision_override: str = ""


# ---------------------------------------------------------------------------
# Endpunkte
# ---------------------------------------------------------------------------

@router.get("/hardware", response_model=HardwareResponse)
def get_hardware(
    _user: User = Depends(get_current_user),
):
    """Gibt erkannte Hardware und berechnetes Tier zurück."""
    info = hw_service.get_hardware_info()
    return HardwareResponse(**info.__dict__)


@router.get("/recommendation", response_model=RecommendationResponse)
def get_recommendation(
    _user: User = Depends(get_current_user),
):
    """
    Gibt Modell-Empfehlung basierend auf erkannter Hardware zurück.
    Prüft welche Modelle bereits lokal vorhanden sind.
    """
    info = hw_service.get_hardware_info()
    tier = info.tier
    models = MODEL_TIERS[tier]

    # Overrides aus Settings berücksichtigen
    llm = settings.model_llm_override or models["llm"]
    embedding = settings.model_embedding_override or models["embedding"]
    vision = settings.model_vision_override or models["vision"]

    # VRAM-Schätzung (LLM + Embedding + Vision parallel)
    vram_est = (
        VRAM_ESTIMATES.get(llm, 0)
        + VRAM_ESTIMATES.get(embedding, 0)
        + VRAM_ESTIMATES.get(vision, 0)
    )

    warnings = list(info.warnings)
    vram_gb = info.vram_total_mb / 1024
    if vram_est > vram_gb > 0:
        warnings.append(
            f"Geschätzter VRAM-Bedarf ({vram_est:.1f} GB) übersteigt "
            f"verfügbaren VRAM ({vram_gb:.1f} GB). "
            "Ollama lagert Layer auf RAM aus → langsamere Inferenz."
        )

    ollama_running = ollama.is_ollama_running()

    return RecommendationResponse(
        tier=tier,
        llm=llm,
        embedding=embedding,
        vision=vision,
        vram_estimate_gb=round(vram_est, 2),
        llm_available=ollama.is_model_available(llm) if ollama_running else False,
        embedding_available=ollama.is_model_available(embedding) if ollama_running else False,
        vision_available=ollama.is_model_available(vision) if ollama_running else False,
        ollama_running=ollama_running,
        warnings=warnings,
    )


@router.post("/models/pull")
async def pull_model(
    body: PullRequest,
    _user: User = Depends(get_current_user),
):
    """
    Startet einen Ollama-Pull und streamt den Fortschritt als
    Server-Sent-Events. Dies ist der einzige erlaubte Online-Schritt
    (Modell-Download muss vom Nutzer explizit ausgelöst werden).
    """
    if not ollama.is_ollama_running():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ollama-Daemon ist nicht erreichbar. Bitte Ollama starten.",
        )

    async def event_stream():
        try:
            async for chunk in ollama.pull_model_stream(body.model):
                yield chunk
        except Exception as e:
            import json as _json
            yield _json.dumps({"error": str(e)}) + "\n"

    return StreamingResponse(
        event_stream(),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no"},
    )


@router.get("/models", response_model=list[dict])
def list_models(
    _user: User = Depends(get_current_user),
):
    """Gibt alle lokal vorhandenen Ollama-Modelle zurück."""
    if not ollama.is_ollama_running():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ollama-Daemon ist nicht erreichbar.",
        )
    return ollama.list_local_models()


@router.get("/settings", response_model=SettingsResponse)
def get_settings(
    _user: User = Depends(get_current_user),
):
    """Gibt aktuelle Modell-Einstellungen zurück."""
    return SettingsResponse(
        ollama_base_url=settings.ollama_base_url,
        model_llm_override=settings.model_llm_override,
        model_embedding_override=settings.model_embedding_override,
        model_vision_override=settings.model_vision_override,
    )


@router.post("/settings", response_model=SettingsResponse)
def update_settings(
    body: SettingsUpdateRequest,
    _admin: User = Depends(get_admin_user),
):
    """
    Setzt Modell-Overrides zur Laufzeit (überschreibt .env-Werte im Speicher).
    Für persistente Änderungen die .env-Datei anpassen und Server neu starten.
    Nur für Admins.
    """
    settings.model_llm_override = body.model_llm_override
    settings.model_embedding_override = body.model_embedding_override
    settings.model_vision_override = body.model_vision_override

    return SettingsResponse(
        ollama_base_url=settings.ollama_base_url,
        model_llm_override=settings.model_llm_override,
        model_embedding_override=settings.model_embedding_override,
        model_vision_override=settings.model_vision_override,
    )
