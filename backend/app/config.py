from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Sicherheit
    secret_key: str = "change-me-to-a-random-secret"
    token_expire_minutes: int = 60

    # Datenbank
    database_url: str = "sqlite:///./storage/app.db"

    # Dateispeicher
    storage_path: str = "./storage"

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_timeout: int = 120  # Sekunden

    # Modell-Overrides (leer = auto-Tier-Auswahl)
    model_llm_override: str = ""
    model_embedding_override: str = ""
    model_vision_override: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


settings = Settings()

# ---------------------------------------------------------------------------
# Tier-Modell-Mapping (editierbar ohne Code-Änderung via model_tiers.yaml,
# hier als Python-Dict als sicherer Startwert)
# ---------------------------------------------------------------------------

MODEL_TIERS: dict[str, dict[str, str]] = {
    "low": {
        "llm":       "phi4-mini",
        "embedding": "nomic-embed-text",
        "vision":    "moondream",
    },
    "mid": {
        "llm":       "llama3.1:8b",
        "embedding": "nomic-embed-text",
        "vision":    "llava:7b",
    },
    "high": {
        "llm":       "qwen3:32b",
        "embedding": "bge-m3",
        "vision":    "qwen2.5-vl:32b",
    },
}

# VRAM-Schätzung in GB pro Modell (Q4_K_M, Richtwerte)
VRAM_ESTIMATES: dict[str, float] = {
    "phi4-mini":        3.0,
    "llama3.2:8b":      5.5,
    "qwen3:32b":       21.0,
    "nomic-embed-text": 0.6,
    "bge-m3":           1.2,
    "moondream":        1.7,
    "qwen2.5-vl:7b":    5.5,
    "qwen2.5-vl:32b":  22.0,
}
