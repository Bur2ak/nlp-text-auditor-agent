"""Ajan yapılandırması (.env'den okunur, bkz. .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    # OpenAI uyumlu herhangi bir uç nokta: Ollama (yerel), Gemini, Claude, OpenAI...
    base_url: str = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
    api_key: str = os.getenv("LLM_API_KEY", "ollama")
    model: str = os.getenv("LLM_MODEL", "qwen3:4b-instruct-2507-q4_K_M")
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))
    max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "14"))
    # qwen3 gibi "düşünen" modellerde düşünme modunu kapatır (/no_think): çok daha hızlı
    disable_thinking: bool = os.getenv("LLM_DISABLE_THINKING", "0").lower() in ("1", "true", "yes")
    llm_timeout: float = float(os.getenv("LLM_TIMEOUT", "180"))

    @property
    def is_local(self) -> bool:
        return "localhost" in self.base_url or "127.0.0.1" in self.base_url


settings = Settings()
