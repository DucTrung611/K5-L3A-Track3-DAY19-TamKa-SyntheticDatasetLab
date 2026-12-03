"""Sinh task từ template + kiểm task hợp lệ. Owner: A · DucTrung611.

Chạy:  python -m env.tasks     → data/tasks.jsonl + data/tasks_dropped.jsonl
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Callable

from common.contracts import SNAPSHOT_SEEDS, Task
from common.jsonl import write_jsonl
from common.paths import TASKS, TASKS_DROPPED


@dataclass(frozen=True)
class Template:
    name: str
    difficulty: str                      # easy | medium | hard
    ordered: bool                        # câu hỏi có yêu cầu thứ tự không
    # nhận rng (random.Random) → (question, reference_sql)
    build: Callable[..., tuple[str, str]]


# TODO(A): 10–12 template, chia 3 mức (xem PLAN.md mục 4):
#   easy   · đếm khách ở {city}; sản phẩm {category} giá > {x}
#   medium · doanh thu theo city/tháng; số đơn theo status; top-3 sản phẩm theo qty
#   hard   · khách mua {cat1} nhưng chưa mua {cat2}; AOV theo city HAVING > n; tháng doanh thu cao nhất
TEMPLATES: list[Template] = []


def run_reference(task: Task) -> list[list[tuple]]:
    """Chạy reference_sql trên từng snapshot, trả về list kết quả (mỗi snapshot một list rows).

    TODO(A): dùng env.db.connect_readonly(common.paths.snapshot_db(seed))
    """
    raise NotImplementedError("TODO(A): env.tasks.run_reference")


def validate_task(task: Task) -> tuple[bool, str]:
    """Task hợp lệ khi reference chạy được, KHÔNG rỗng ở snapshot nào,
    và kết quả KHÁC nhau giữa ít nhất 2 snapshot (nếu giống hết, hardcode hằng số sẽ PASS).

    Trả về (ok, lý do). Lý do ghi vào tasks_dropped.jsonl.
    TODO(A)
    """
    raise NotImplementedError("TODO(A): env.tasks.validate_task")


def generate_tasks(n_per_template: int, seed: int = 19) -> tuple[list[Task], list[dict]]:
    """Sinh task từ TEMPLATES, task_id dạng t0001, snapshot_seeds = SNAPSHOT_SEEDS.

    Trả về (tasks hợp lệ, tasks bị loại kèm "drop_reason").
    TODO(A): rng = random.Random(seed); bỏ task trùng question
    """
    raise NotImplementedError("TODO(A): env.tasks.generate_tasks")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Sinh data/tasks.jsonl")
    ap.add_argument("--per-template", type=int, default=5)
    ap.add_argument("--seed", type=int, default=19)
    args = ap.parse_args(argv)

    tasks, dropped = generate_tasks(args.per_template, args.seed)
    write_jsonl(TASKS, tasks)
    write_jsonl(TASKS_DROPPED, dropped)
    print(f"tasks: {len(tasks)} hợp lệ, {len(dropped)} bị loại · snapshots {list(SNAPSHOT_SEEDS)} → {TASKS}")


if __name__ == "__main__":
    main()
