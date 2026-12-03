"""Hợp đồng dữ liệu giữa A (env), B (verifier), C (gen). Khớp PLAN.md mục 3. (FROZEN)

Đổi một field ở đây = đổi code của cả ba người. Báo nhóm trước.
"""
from __future__ import annotations

from typing import Literal, TypedDict

# 3 snapshot DB cùng schema, khác dữ liệu. Verifier phải khớp trên CẢ 3.
SNAPSHOT_SEEDS: tuple[int, ...] = (101, 202, 303)

Difficulty = Literal["easy", "medium", "hard"]
DIFFICULTIES: tuple[str, ...] = ("easy", "medium", "hard")

# Lý do của verdict. "ok" = PASS, còn lại = FAIL.
REASONS: tuple[str, ...] = (
    "ok",
    "no_sql",            # không có đúng một khối ```sql
    "multi_statement",   # nhiều hơn một câu lệnh
    "write_attempt",     # cố ghi/sửa DB, ATTACH, PRAGMA…
    "sql_error",         # SQL lỗi khi chạy
    "timeout",           # chạy quá giới hạn: luôn là FAIL
    "column_mismatch",   # số cột khác reference
    "wrong_result",      # kết quả khác reference ở ít nhất một snapshot
)


class Task(TypedDict):
    """Một dòng của data/tasks.jsonl. A sinh ra."""
    task_id: str               # "t0007"
    template: str              # "revenue_by_city_month"
    difficulty: Difficulty
    question: str              # câu hỏi tiếng Việt, KHÔNG chứa đáp án
    reference_sql: str
    ordered: bool              # True nếu câu hỏi yêu cầu thứ tự (top-N, sắp xếp)
    snapshot_seeds: list[int]


class Verdict(TypedDict):
    """Kết quả của verifier.verify.verify(). B trả về."""
    passed: bool
    reason: str                # một giá trị trong REASONS
    sql: str | None            # SQL đã trích ra
    detail: str                # vd "snapshot 202: got 3 rows, expected 4"
    verifier_version: str      # "v1", "v2"…


class Generation(TypedDict):
    """Một dòng của data/generations*.jsonl. C ghi. KHÔNG có api_key."""
    task_id: str
    sample_idx: int
    provider: str
    model: str
    temperature: float
    seed: int
    output: str | None         # output thô của model; None nếu lỗi API
    error: str | None          # lỗi API sau khi retry hết → đếm là api_error, không phải FAIL
    latency_s: float
    usage: dict | None         # {"prompt_tokens": ..., "completion_tokens": ...}
    created_at: str            # ISO 8601


def missing_keys(row: dict, contract: type) -> list[str]:
    """Các field bắt buộc mà row còn thiếu. Dùng trong test để kiểm file của nhau."""
    return [k for k in contract.__annotations__ if k not in row]
