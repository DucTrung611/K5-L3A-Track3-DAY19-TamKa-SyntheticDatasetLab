"""Chấm toàn bộ generations → lọc → dedupe → dataset/ + stats.json. Owner: C · tuanhieu1162004-hub.

Không gọi API: chạy lại bao nhiêu lần cũng được (vd sau khi B vá verifier lên v2).
Chạy:  python -m gen.build_dataset
"""
from __future__ import annotations

import argparse
from collections import Counter

from common.contracts import Generation, Task, Verdict
from common.jsonl import read_jsonl, write_json, write_jsonl
from common.paths import GENERATIONS, KEPT, REJECTED, STATS, TASKS, VERDICTS

REJECTED_PER_REASON = 3


def latest_generations(rows: list[Generation]) -> list[Generation]:
    """Mỗi (task_id, sample_idx) giữ bản ghi cuối cùng trong file (bản resume mới nhất)."""
    latest: dict[tuple[str, int], Generation] = {}
    for r in rows:
        latest[(r["task_id"], r["sample_idx"])] = r
    return [latest[k] for k in sorted(latest)]


def normalize_sql(sql: str) -> str:
    """Khoá dedupe: lowercase, gộp khoảng trắng, bỏ ';' cuối."""
    return " ".join(sql.lower().split()).rstrip(";").strip()


def verify_all(tasks: dict[str, Task], gens: list[Generation]) -> list[dict]:
    """Gọi verifier.verify.verify cho từng generation có output.

    TODO(C): mỗi dòng verdicts.jsonl = {"task_id", "sample_idx", **Verdict}.
    Generation có error (lỗi API) → KHÔNG verify, đánh dấu reason="api_error", không tính vào pass rate.
    """
    raise NotImplementedError("TODO(C): gen.build_dataset.verify_all")


def select_kept(tasks: dict[str, Task], verdicts: list[dict]) -> list[dict]:
    """PASS + dedupe theo (task_id, normalize_sql(sql)).

    TODO(C): mỗi dòng kept = {"task_id", "question", "difficulty", "sql", "model", "verifier_version"}
    """
    raise NotImplementedError("TODO(C): gen.build_dataset.select_kept")


def select_rejected(verdicts: list[dict], gens: list[Generation]) -> list[dict]:
    """Tối đa REJECTED_PER_REASON mẫu cho mỗi reason FAIL, chọn bằng random.Random(19) để chọn lại được.

    TODO(C): mỗi dòng = {"task_id", "sample_idx", "reason", "detail", "output"}
    """
    raise NotImplementedError("TODO(C): gen.build_dataset.select_rejected")


def compute_stats(tasks: dict[str, Task], gens: list[Generation], verdicts: list[dict], kept: list[dict]) -> dict:
    """TODO(C): đủ các field ở PLAN.md mục 4 (C · stats.json):
    n_tasks, k, n_generations, n_api_error, n_pass, pass_rate, pass_rate_by_difficulty,
    tasks_any_pass, tasks_mixed, tasks_all_pass, tasks_all_fail, reasons (Counter),
    n_dedup_removed, n_kept, provider, model, temperature, verifier_version, prompt_version,
    date, total_tokens.
    README CHỈ lấy số từ file này.
    """
    raise NotImplementedError("TODO(C): gen.build_dataset.compute_stats")


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="Chấm + lọc + thống kê, không gọi API").parse_args(argv)
    tasks = {t["task_id"]: t for t in read_jsonl(TASKS)}
    gens = latest_generations(read_jsonl(GENERATIONS))
    if not gens:
        raise SystemExit(f"Chưa có {GENERATIONS}: chạy python -m gen.generate (hoặc --merge N) trước")

    verdicts = verify_all(tasks, gens)
    write_jsonl(VERDICTS, verdicts)
    kept = select_kept(tasks, verdicts)
    write_jsonl(KEPT, kept)
    write_jsonl(REJECTED, select_rejected(verdicts, gens))
    stats = compute_stats(tasks, gens, verdicts, kept)
    write_json(STATS, stats)
    print(f"dataset: {len(gens)} lượt → {stats.get('n_pass')} PASS → giữ {len(kept)} · lý do: {dict(Counter(v['reason'] for v in verdicts))}")


if __name__ == "__main__":
    main()
