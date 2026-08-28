from __future__ import annotations

from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Smart Restock Inventory API"
    debug: bool = True
    database_url: str = "sqlite:///./inventory.db"
    cors_origins: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Demand / reorder
    demand_lookback_days: int = 30

    # Alert engine
    alert_cooldown_hours: float = 4.0

    # Simulation engine
    simulation_enabled: bool = True
    simulation_interval_seconds: int = 15
    # Wall-clock seconds representing one simulated day, used only to convert
    # lead_time_days into a real delay before a queued restock's receipt
    # fires. Does not affect lead_time_days itself anywhere it's used for
    # reorder-point math or displayed to the user.
    simulation_time_scale_seconds: int = 90

    # LLM (Groq). llama-3.3-70b-versatile was deprecated/removed from Groq's
    # production lineup; gpt-oss-20b is the current fast, JSON-mode-capable
    # general model, well suited to this app's short calls (filter
    # extraction, brief summaries, per-anomaly explanations).
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"


settings = Settings()
