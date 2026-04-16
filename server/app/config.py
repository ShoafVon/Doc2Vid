import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Search for .env in multiple possible locations
_env_candidates = [
    Path(__file__).parent.parent / ".env",         # server/.env
    Path.cwd() / ".env",                           # CWD/.env
    Path.cwd() / "server" / ".env",               # CWD/server/.env
]
_env_file = None
for candidate in _env_candidates:
    if candidate.exists():
        _env_file = str(candidate)
        break


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_file,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # Storage
    storage_root: str = "/tmp/doc2vid_projects"

    # LLM API
    llm_provider: str = "qwen"  # qwen | claude
    llm_api_key: str = ""
    llm_base_url: str = ""  # for Qwen: https://dashscope.aliyuncs.com/compatible-mode/v1
    llm_model: str = "qwen-max"

    # TTS
    tts_provider: str = "cosyvoice"  # cosyvoice | fish_speech
    cosyvoice_model_path: str = ""
    fish_speech_model_path: str = ""
    tts_service_url: str = "http://localhost:8080"

    # Whisper
    whisper_service_url: str = "http://localhost:8081"

    # Manim
    manim_quality: str = "ql"  # ql (480p) | qh (1080p) | qk (4k)
    render_backend: str = "auto"  # auto | manim | moviepy


settings = Settings()
