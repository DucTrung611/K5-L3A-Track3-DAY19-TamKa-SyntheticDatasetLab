"""SQLEnv: gói đủ 4 phần của một environment (reset / actions / step / verify). Owner: A · DucTrung611.

Bản cơ bản là single-turn: reset → model viết 1 SQL → verify.
step() để dành cho bản multi-turn (model xem lỗi/kết quả rồi sửa), nếu còn thời gian.
"""
from __future__ import annotations

from common.contracts import Task, Verdict
from common.jsonl import read_jsonl
from common.paths import TASKS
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

    def step(self, sql: str) -> dict:
        """Chạy SQL read-only trên snapshot đầu, trả vài dòng đầu hoặc lỗi (cho bản multi-turn).

        TODO(A, tuỳ chọn): dùng verifier.verify.run_readonly của B, giới hạn 5 dòng.
        """
        raise NotImplementedError("TODO(A, tuỳ chọn): env.env.SQLEnv.step")

    def verify(self, output_text: str) -> Verdict:
        from verifier.verify import verify  # import muộn để env không phụ thuộc verifier lúc import
        assert self.task is not None, "gọi reset() trước"
        return verify(self.task, output_text)
