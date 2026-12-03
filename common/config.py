"""Đọc cấu hình LLM từ biến môi trường và file .env (không cần python-dotenv). (FROZEN)

Biến môi trường thật được ưu tiên hơn .env. Không bao giờ in hay ghi API key ra file.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .paths import ROOT


def load_env(path: Path | None = None) -> None:
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class LLMConfig:
    provider: str      # groq | gemini | openrouter | openai | ollama | mock
    base_url: str
    api_key: str
    model: str

    def public(self) -> dict:
        """Phần được phép ghi vào generations/stats: KHÔNG có api_key."""
        return {"provider": self.provider, "base_url": self.base_url, "model": self.model}


def llm_config(mock: bool = False) -> LLMConfig:
    load_env()
    if mock or os.environ.get("LLM_PROVIDER", "").lower() == "mock":
        return LLMConfig("mock", "", "", "mock")
    cfg = LLMConfig(
        provider=os.environ.get("LLM_PROVIDER", "").lower(),
        base_url=os.environ.get("LLM_BASE_URL", "").rstrip("/"),
        api_key=os.environ.get("LLM_API_KEY", ""),
        model=os.environ.get("LLM_MODEL", ""),
    )
    missing = [k for k, v in [("LLM_BASE_URL", cfg.base_url), ("LLM_API_KEY", cfg.api_key), ("LLM_MODEL", cfg.model)] if not v]
    if missing:
        raise SystemExit(f"Thiếu {', '.join(missing)}: copy .env.example thành .env rồi điền, hoặc chạy với --mock.")
    return cfg
