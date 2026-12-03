"""SQLEnv: gói đủ 4 phần của một environment (reset / actions / step / verify). Owner: A · DucTrung611.

Bản cơ bản là single-turn: reset → model viết 1 SQL → verify.
step() để dành cho bản multi-turn (model xem lỗi/kết quả rồi sửa), nếu còn thời gian.
"""
from __future__ import annotations

import sqlite3
import time

from common.contracts import Task, Verdict
from common.jsonl import read_jsonl
from common.paths import TASKS, snapshot_db
from env.db import connect_readonly
from env.prompt import render_prompt


class SQLEnv:
    # actions: model chỉ được làm một việc là nộp một câu SELECT trong khối ```sql
    actions = ("submit_sql",)

    def __init__(self, tasks: list[Task] | None = None):
        self.tasks: list[Task] = tasks if tasks is not None else read_jsonl(TASKS)
        self.task: Task | None = None
        self.history: list[dict] = []

    def reset(self, seed: int) -> dict:
        """Chọn task theo seed (cùng seed → cùng task). Trả {"task": ..., "prompt": ...}."""
        if not self.tasks:
            raise RuntimeError("Chưa có data/tasks.jsonl: chạy python -m env.tasks")
        self.task = self.tasks[seed % len(self.tasks)]
        self.history = []
        return {"task": self.task, "prompt": render_prompt(self.task)}

    def step(self, sql: str, preview_rows: int = 5, timeout_s: float = 2.0) -> dict:
        """Chạy SQL read-only trên snapshot đầu, trả vài dòng đầu hoặc lỗi (cho bản multi-turn).

        Đây là quan sát cho model, KHÔNG phải verifier: chỉ chạy trên 1 snapshot, không so đáp án.
        Ghi mọi bước vào self.history (trajectory).
        """
        assert self.task is not None, "gọi reset() trước"
        con = connect_readonly(snapshot_db(self.task["snapshot_seeds"][0]))
        deadline = time.monotonic() + timeout_s
        con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
        try:
            cur = con.execute(sql)
            rows = cur.fetchmany(preview_rows + 1)
            obs = {"ok": True, "columns": [d[0] for d in cur.description or []],
                   "rows": rows[:preview_rows], "truncated": len(rows) > preview_rows}
        except sqlite3.Error as e:
            obs = {"ok": False, "error": str(e)}
        finally:
            con.close()
        self.history.append({"action": "submit_sql", "sql": sql, "observation": obs})
        return obs

    def verify(self, output_text: str) -> Verdict:
        from verifier.verify import verify  # import muộn để env không phụ thuộc verifier lúc import
        assert self.task is not None, "gọi reset() trước"
        return verify(self.task, output_text)
