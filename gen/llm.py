"""Client chuẩn OpenAI (/chat/completions) cho mọi provider + MockLLM. Owner: C · tuanhieu1162004-hub.

Provider/model đọc từ .env (common/config.py). Xem bảng provider ở PLAN.md mục 3.3.
Không bao giờ log hay ghi api_key.
"""
from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import isfinite

from common.config import LLMConfig, llm_config

MAX_RETRIES = 5
REQUEST_TIMEOUT_S = 60
MAX_TOKENS = 512


def retry_delay(retry_after: str | None, attempt: int) -> float:
    fallback = 2 ** (attempt + 1)
    if not retry_after:
        return fallback
    try:
        delay = float(retry_after)
    except ValueError:
        try:
            when = parsedate_to_datetime(retry_after)
            delay = (when - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return fallback
    return max(0, delay) if isfinite(delay) else fallback


@dataclass
class Completion:
    text: str | None          # None nếu lỗi
    error: str | None         # lỗi API sau khi retry hết
    latency_s: float
    usage: dict | None


class LLMClient:
    def __init__(self, cfg: LLMConfig):
        self.cfg = cfg

    @property
    def sends_temperature(self) -> bool:
        return not (self.cfg.provider == "openai" and self.cfg.model == "gpt-6-luna")

    def complete(self, prompt: str, *, temperature: float, seed: int) -> Completion:
        """POST chat/completions, retry HTTP 429 và 5xx."""
        body = {
            "model": self.cfg.model,
            "messages": [{"role": "user", "content": prompt}],
            "seed": seed,
        }
        if self.sends_temperature:
            body.update(temperature=temperature, max_tokens=MAX_TOKENS)
        else:
            body["max_completion_tokens"] = 1024
        request = urllib.request.Request(
            f"{self.cfg.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.cfg.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        started = time.monotonic()
        for attempt in range(MAX_RETRIES + 1):
            try:
                with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_S) as response:
                    payload = json.load(response)
                content = payload["choices"][0]["message"]["content"]
                if not isinstance(content, str):
                    raise ValueError("missing text")
                usage = payload.get("usage")
                return Completion(content, None, time.monotonic() - started, usage if isinstance(usage, dict) else None)
            except urllib.error.HTTPError as exc:
                error = f"HTTP {exc.code}"
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                exc.close()
                if attempt == MAX_RETRIES or not (exc.code == 429 or 500 <= exc.code < 600):
                    break
                time.sleep(retry_delay(retry_after, attempt))
            except OSError:
                error = "Lỗi kết nối hoặc hết thời gian chờ API"
                break
            except (ValueError, KeyError, IndexError, TypeError):
                error = "Phản hồi API sai định dạng"
                break
        return Completion(None, error, time.monotonic() - started, None)


class MockLLM:
    """Giả model để test pipeline khi chưa có key: trả reference SQL / SQL sai / rác theo tỉ lệ."""

    def __init__(self, p_correct: float = 0.5, p_garbage: float = 0.1):
        self.cfg = llm_config(mock=True)
        self.p_correct = p_correct
        self.p_garbage = p_garbage

    def complete(self, prompt: str, *, temperature: float, seed: int, task: dict | None = None) -> Completion:
        if task is None:
            raise ValueError("MockLLM cần task để đọc SQL tham chiếu")
        draw = random.Random(seed).random()
        if draw < self.p_correct:
            output = f"```sql\n{task['reference_sql']}\n```"
        elif draw < self.p_correct + self.p_garbage:
            output = "Tôi chưa tìm được câu truy vấn phù hợp."
        else:
            output = "```sql\nSELECT 0\n```"
        return Completion(output, None, 0.0, None)


def get_client(mock: bool = False) -> LLMClient | MockLLM:
    cfg = llm_config(mock=mock)
    return MockLLM() if cfg.provider == "mock" else LLMClient(cfg)
