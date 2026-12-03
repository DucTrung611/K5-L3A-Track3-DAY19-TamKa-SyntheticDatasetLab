"""Verifier: output thô của model → PASS/FAIL + lý do. Owner: B · gitchung-mmm.

Hợp đồng: verify(task, output_text) -> Verdict (common/contracts.py, PLAN.md mục 3.2).
Mỗi lần vá lỗ hổng: tăng VERIFIER_VERSION, ghi vào notes/verifier.md, chấm lại toàn pool.

Thử nhanh:  python -m verifier.verify --task-id t0001 --sql "SELECT COUNT(*) FROM customers"
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from common.contracts import Task, Verdict

VERIFIER_VERSION = "v1"
TIMEOUT_S = 2.0
MAX_OUTPUT_CHARS = 20_000
FLOAT_DIGITS = 2


class VerifyFail(Exception):
    """Ném ra trong các bước kiểm, verify() bắt lại và đổi thành Verdict FAIL."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


def extract_sql(output_text: str | None) -> str:
    """Lấy SQL trong ĐÚNG MỘT khối ```sql ... ```.

    TODO(B):
    - None / rỗng / dài hơn MAX_OUTPUT_CHARS / 0 hoặc >1 khối  → VerifyFail("no_sql")
    - nhiều câu lệnh (dùng sqlite3.complete_statement để tách)  → VerifyFail("multi_statement")
    - bỏ ';' cuối, strip khoảng trắng
    """
    raise NotImplementedError("TODO(B): verifier.verify.extract_sql")


def run_readonly(db_path: Path, sql: str, timeout_s: float = TIMEOUT_S) -> tuple[list[str], list[tuple]]:
    """Chạy SQL chỉ đọc, trả (tên cột, rows).

    TODO(B):
    - mở `file:...?mode=ro` (uri=True) + PRAGMA query_only = ON
    - con.set_authorizer: chỉ cho SQLITE_SELECT / SQLITE_READ / SQLITE_FUNCTION (+ RECURSIVE)
      cái khác → VerifyFail("write_attempt")
    - con.set_progress_handler: quá timeout_s → ngắt → VerifyFail("timeout")   (timeout LUÔN là FAIL)
    - sqlite3.Error khác → VerifyFail("sql_error", str(e))
    """
    raise NotImplementedError("TODO(B): verifier.verify.run_readonly")


def normalize_rows(rows: list[tuple], ordered: bool) -> list[tuple]:
    """Làm tròn số thực FLOAT_DIGITS chữ số; nếu not ordered thì sort để so như multiset.

    TODO(B): cẩn thận sort khi lẫn None/int/str (sort theo key repr hoặc (type, value))
    """
    raise NotImplementedError("TODO(B): verifier.verify.normalize_rows")


def verify(task: Task, output_text: str | None) -> Verdict:
    """Kiểm theo thứ tự: extract → chạy trên MỌI snapshot của task → so với reference_sql.

    TODO(B):
    for seed in task["snapshot_seeds"]:
        cols, got = run_readonly(snapshot_db(seed), sql)
        _, exp = run_readonly(snapshot_db(seed), task["reference_sql"])
        số cột khác            → column_mismatch
        normalize khác nhau    → wrong_result (detail ghi snapshot nào, mấy dòng)
    hết → passed=True, reason="ok"
    Mọi VerifyFail → passed=False, reason=e.reason. Exception lạ cũng là FAIL (reason="sql_error").
    """
    raise NotImplementedError("TODO(B): verifier.verify.verify")


def _verdict(passed: bool, reason: str, sql: str | None, detail: str = "") -> Verdict:
    return {"passed": passed, "reason": reason, "sql": sql, "detail": detail, "verifier_version": VERIFIER_VERSION}


def main(argv: list[str] | None = None) -> None:
    from common.jsonl import read_jsonl
    from common.paths import TASKS

    ap = argparse.ArgumentParser(description="Chấm thử một SQL cho một task")
    ap.add_argument("--task-id", required=True)
    ap.add_argument("--sql", required=True)
    args = ap.parse_args(argv)
    task = next((t for t in read_jsonl(TASKS) if t["task_id"] == args.task_id), None)
    if task is None:
        raise SystemExit(f"Không có {args.task_id} trong {TASKS}")
    print(verify(task, f"```sql\n{args.sql}\n```"))


if __name__ == "__main__":
    main()
