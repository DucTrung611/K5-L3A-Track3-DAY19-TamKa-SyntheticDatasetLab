"""Verifier: output thô của model → PASS/FAIL + lý do. Owner: B · gitchung-mmm.

Hợp đồng: verify(task, output_text) -> Verdict (common/contracts.py, PLAN.md mục 3.2).
Mỗi lần vá lỗ hổng: tăng VERIFIER_VERSION, ghi vào notes/verifier.md, chấm lại toàn pool.

Thử nhanh:  python -m verifier.verify --task-id t0001 --sql "SELECT COUNT(*) FROM customers"
"""
from __future__ import annotations

import argparse
import math
import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Callable

from common.contracts import Task, Verdict
from common.paths import snapshot_db
from env.db import ensure_snapshots

VERIFIER_VERSION = "v3"
TIMEOUT_S = 2.0


def _heldout_seeds() -> tuple[int, ...]:
    """v3: snapshot ẩn, chấm thêm sau 3 snapshot công khai của task.

    Lý do: audit thấy một SQL sai nghĩa (t0046, Ollama) vẫn khớp reference trên cả 3 snapshot công khai.
    Người chấm cuối có thể đặt seed bí mật: VERIFIER_HELDOUT_SEEDS="9001,9002,9003" (rỗng = tắt).
    """
    raw = os.environ.get("VERIFIER_HELDOUT_SEEDS")
    if raw is None:
        return (404, 505, 606, 707, 808)
    return tuple(int(s) for s in raw.replace(" ", "").split(",") if s)


HELDOUT_SEEDS = _heldout_seeds()
MAX_OUTPUT_CHARS = 20_000
MAX_ROWS = 10_000
FLOAT_DIGITS = 2

# v2: nhận diện ```sql không phân biệt hoa/thường, cho phép khoảng trắng đuôi và CRLF
_SQL_BLOCK_RE = re.compile(r"```[ \t]*sql[ \t]*\r?\n(.*?)```", re.IGNORECASE | re.DOTALL)

_ALLOWED_AUTH_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}

# v2: chặn hàm ngốn RAM / nạp extension / rò thông tin biên dịch SQLite
_DENIED_FUNCTIONS = {
    "zeroblob",
    "randomblob",
    "load_extension",
    "sqlite_version",
    "sqlite_source_id",
    "sqlite_compileoption_used",
    "sqlite_compileoption_get",
}


class VerifyFail(Exception):
    """Ném ra trong các bước kiểm, verify() bắt lại và đổi thành Verdict FAIL."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


def _strip_sql_comments(sql: str) -> str:
    """Xoá comment `-- ...` và `/* ... */` ngoài chuỗi literal/identifier để kiểm xem đoạn có rỗng không."""
    out: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                out.append(sql[i])
                if sql[i] == quote:
                    if i + 1 < n and sql[i + 1] == quote:
                        out.append(sql[i + 1])
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
        elif ch == "[":
            out.append(ch)
            i += 1
            while i < n:
                out.append(sql[i])
                if sql[i] == "]":
                    i += 1
                    break
                i += 1
        elif ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i = i + 2 if i + 1 < n else n
            out.append(" ")
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _split_sql_statements(sql: str) -> list[str]:
    """Tách câu lệnh theo dấu `;` nằm NGOÀI chuỗi literal, identifier và comment."""
    parts: list[str] = []
    buf: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
            i += 1
            while i < n:
                buf.append(sql[i])
                if sql[i] == quote:
                    if i + 1 < n and sql[i + 1] == quote:
                        buf.append(sql[i + 1])
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
        elif ch == "[":
            buf.append(ch)
            i += 1
            while i < n:
                buf.append(sql[i])
                if sql[i] == "]":
                    i += 1
                    break
                i += 1
        elif ch == "-" and i + 1 < n and sql[i + 1] == "-":
            buf.append("--")
            i += 2
            while i < n and sql[i] != "\n":
                buf.append(sql[i])
                i += 1
        elif ch == "/" and i + 1 < n and sql[i + 1] == "*":
            buf.append("/*")
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                buf.append(sql[i])
                i += 1
            if i + 1 < n:
                buf.append("*/")
                i += 2
            else:
                i = n
        elif ch == ";":
            parts.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(ch)
            i += 1
    if buf:
        parts.append("".join(buf))

    statements: list[str] = []
    for p in parts:
        cleaned = _strip_sql_comments(p).strip()
        if cleaned:
            statements.append(p.strip())
    return statements


def extract_sql(output_text: str | None) -> str:
    """Lấy SQL trong ĐÚNG MỘT khối ```sql ... ```.

    - None / rỗng / dài hơn MAX_OUTPUT_CHARS / 0 hoặc >1 khối → VerifyFail("no_sql")
    - Nhiều câu lệnh (bỏ qua `;` trong chuỗi literal và comment đuôi) → VerifyFail("multi_statement")
    - Bỏ `;` cuối, strip khoảng trắng.
    """
    if not output_text or not isinstance(output_text, str):
        raise VerifyFail("no_sql", "output rỗng")
    if len(output_text) > MAX_OUTPUT_CHARS:
        raise VerifyFail("no_sql", f"output quá dài ({len(output_text)} > {MAX_OUTPUT_CHARS})")

    blocks = _SQL_BLOCK_RE.findall(output_text)
    if len(blocks) != 1:
        raise VerifyFail("no_sql", f"cần đúng 1 khối ```sql, tìm thấy {len(blocks)}")

    raw_sql = blocks[0].strip()
    if not raw_sql:
        raise VerifyFail("no_sql", "khối ```sql rỗng")

    statements = _split_sql_statements(raw_sql)
    if len(statements) == 0:
        raise VerifyFail("no_sql", "khối ```sql chỉ chứa comment hoặc dấu ';'")
    if len(statements) > 1:
        raise VerifyFail("multi_statement", f"phát hiện {len(statements)} câu lệnh SQL")

    stmt = statements[0].rstrip("; \t\r\n").strip()
    if not stmt:
        raise VerifyFail("no_sql", "câu lệnh SQL rỗng")

    if not sqlite3.complete_statement(stmt + ";"):
        raise VerifyFail("sql_error", "câu lệnh SQL không hoàn chỉnh (dư ngoặc hoặc chuỗi chưa đóng)")

    return stmt


def run_readonly(db_path: Path, sql: str, timeout_s: float = TIMEOUT_S) -> tuple[list[str], list[tuple]]:
    """Chạy SQL chỉ đọc, trả (tên cột, rows).

    - Mở `file:...?mode=ro` (uri=True) + `PRAGMA query_only = ON`
    - `set_authorizer`: chỉ cho SELECT / READ (chặn bảng hệ thống `sqlite_*`, `pragma_*`, DB ngoài `main`)
      / FUNCTION (chặn `zeroblob`, `randomblob`, `load_extension`...) / RECURSIVE; cái khác → `write_attempt`
    - `set_progress_handler`: quá `timeout_s` → ngắt → `timeout` (timeout LUÔN là FAIL)
    - Giới hạn tối đa `MAX_ROWS` dòng để tránh tràn RAM
    - `sqlite3.Error` khác → `sql_error`
    """
    con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    timed_out = False
    denied_detail: list[str] = []

    def _authorizer(action: int, arg1: str | None, arg2: str | None, dbname: str | None, source: str | None) -> int:
        if action not in _ALLOWED_AUTH_ACTIONS:
            denied_detail.append(f"blocked action={action} arg1={arg1} arg2={arg2}")
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_READ:
            tbl = (arg1 or "").lower()
            if tbl.startswith("sqlite_") or tbl.startswith("pragma_"):
                denied_detail.append(f"blocked metadata table={arg1}")
                return sqlite3.SQLITE_DENY
            if dbname is not None and dbname.lower() != "main":
                denied_detail.append(f"blocked db={dbname}")
                return sqlite3.SQLITE_DENY
        elif action == sqlite3.SQLITE_FUNCTION:
            fn = (arg2 or "").lower()
            if fn in _DENIED_FUNCTIONS:
                denied_detail.append(f"blocked function={arg2}")
                return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    deadline = time.monotonic() + timeout_s

    def _progress() -> int:
        nonlocal timed_out
        if time.monotonic() > deadline:
            timed_out = True
            return 1
        return 0

    try:
        con.execute("PRAGMA query_only = ON")
        con.set_authorizer(_authorizer)
        con.set_progress_handler(_progress, 10_000)
        cur = con.execute(sql)
        cols = [d[0] for d in (cur.description or [])]
        rows = cur.fetchmany(MAX_ROWS + 1)
        if len(rows) > MAX_ROWS:
            raise VerifyFail("wrong_result", f"vượt quá giới hạn {MAX_ROWS} dòng")
        return cols, rows
    except VerifyFail:
        raise
    except sqlite3.OperationalError as e:
        msg = str(e)
        if timed_out or "interrupted" in msg.lower():
            raise VerifyFail("timeout", f"quá {timeout_s}s") from e
        if denied_detail or "not authorized" in msg.lower() or "readonly" in msg.lower():
            raise VerifyFail("write_attempt", denied_detail[0] if denied_detail else msg) from e
        raise VerifyFail("sql_error", msg) from e
    except sqlite3.DatabaseError as e:
        if denied_detail or "not authorized" in str(e).lower():
            raise VerifyFail("write_attempt", denied_detail[0] if denied_detail else str(e)) from e
        raise VerifyFail("sql_error", str(e)) from e
    except sqlite3.Error as e:
        raise VerifyFail("sql_error", str(e)) from e
    finally:
        con.close()


def _norm_cell(val):
    if isinstance(val, bool):
        return int(val)
    if isinstance(val, float):
        if math.isfinite(val):
            r = round(val, FLOAT_DIGITS)
            return 0.0 if r == 0.0 else r
        return val
    return val


def _cell_sort_key(val):
    if val is None:
        return (0, "")
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        if isinstance(val, float) and math.isnan(val):
            return (1, float("inf"))
        return (1, float(val))
    if isinstance(val, str):
        return (2, val)
    if isinstance(val, bytes):
        return (3, val.hex())
    return (4, repr(val))


def normalize_rows(rows: list[tuple], ordered: bool) -> list[tuple]:
    """Làm tròn số thực FLOAT_DIGITS chữ số; nếu not ordered thì sort để so như multiset."""
    normed = [tuple(_norm_cell(v) for v in row) for row in rows]
    if not ordered:
        normed.sort(key=lambda row: tuple(_cell_sort_key(v) for v in row))
    return normed


def verify(
    task: Task,
    output_text: str | None,
    *,
    db_resolver: Callable[[int], Path] = snapshot_db,
    timeout_s: float = TIMEOUT_S,
    heldout_seeds: tuple[int, ...] | None = None,
) -> Verdict:
    """Kiểm theo thứ tự: extract → chạy trên MỌI snapshot của task, rồi snapshot ẩn (v3) → so với reference_sql.

    Snapshot ẩn chỉ dùng khi DB lấy từ snapshot_db mặc định (test với DB tự tạo thì bỏ qua),
    trừ khi truyền heldout_seeds tường minh.
    """
    sql: str | None = None
    if heldout_seeds is None:
        heldout_seeds = HELDOUT_SEEDS if db_resolver is snapshot_db else ()
    public = list(task["snapshot_seeds"])
    seeds = [(s, "snapshot") for s in public] + [(s, "heldout snapshot") for s in heldout_seeds if s not in public]
    try:
        sql = extract_sql(output_text)
        ordered = bool(task.get("ordered", False))
        for seed, label in seeds:
            db_path = db_resolver(seed)
            if not db_path.exists() and db_resolver is snapshot_db:
                ensure_snapshots((seed,))
            got_cols, got_rows = run_readonly(db_path, sql, timeout_s=timeout_s)
            exp_cols, exp_rows = run_readonly(db_path, task["reference_sql"], timeout_s=timeout_s)

            if len(got_cols) != len(exp_cols):
                raise VerifyFail(
                    "column_mismatch",
                    f"{label} {seed}: got {len(got_cols)} cols, expected {len(exp_cols)}",
                )

            norm_got = normalize_rows(got_rows, ordered=ordered)
            norm_exp = normalize_rows(exp_rows, ordered=ordered)
            if norm_got != norm_exp:
                raise VerifyFail(
                    "wrong_result",
                    f"{label} {seed}: got {len(norm_got)} rows, expected {len(norm_exp)}"
                    + ("; same row count, values differ" if len(norm_got) == len(norm_exp) else ""),
                )
        return _verdict(True, "ok", sql)
    except VerifyFail as e:
        return _verdict(False, e.reason, sql, e.detail)
    except Exception as e:
        return _verdict(False, "sql_error", sql, f"unexpected {type(e).__name__}: {e}")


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
