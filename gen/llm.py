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

from common.config import LLMConfig, llm_config

MAX_RETRIES = 5
REQUEST_TIMEOUT_S = 60
MAX_TOKENS = 512


@dataclass
class Completion:
    text: str | None          # None nếu lỗi
    error: str | None         # lỗi API sau khi retry hết
    latency_s: float
    usage: dict | None


class LLMClient:
    def __init__(self, cfg: LLMConfig):
        self.cfg = cfg

    def complete(self, prompt: str, *, temperature: float, seed: int) -> Completion:
        """POST {base_url}/chat/completions, retry 429/5xx với backoff 2s → 4s → 8s…

        TODO(C):
        body = {"model": cfg.model, "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature, "seed": seed, "max_tokens": MAX_TOKENS}
        header Authorization: Bearer {cfg.api_key}, Content-Type: application/json
        - đọc choices[0].message.content và usage
        - HTTPError 429/5xx: đọc header retry-after nếu có, sleep, thử lại tối đa MAX_RETRIES
        - lỗi khác / hết retry: Completion(text=None, error="HTTP 429 ...") (KHÔNG chứa key)
        """
        raise NotImplementedError("TODO(C): gen.llm.LLMClient.complete")


class MockLLM:
    """Giả model để test pipeline khi chưa có key: trả reference SQL / SQL sai / rác theo tỉ lệ."""

    def __init__(self, p_correct: float = 0.5, p_garbage: float = 0.1):
        self.cfg = llm_config(mock=True)
        self.p_correct = p_correct
        self.p_garbage = p_garbage

    def complete(self, prompt: str, *, temperature: float, seed: int, task: dict | None = None) -> Completion:
        """TODO(C): rng = random.Random(seed);
        < p_correct → ```sql {task['reference_sql']} ```;  < p_correct + p_garbage → văn xuôi;
        còn lại → SQL sai (vd SELECT 0 hoặc bỏ điều kiện WHERE).
        """
        raise NotImplementedError("TODO(C): gen.llm.MockLLM.complete")


def get_client(mock: bool = False) -> LLMClient | MockLLM:
    cfg = llm_config(mock=mock)
    return MockLLM() if cfg.provider == "mock" else LLMClient(cfg)
