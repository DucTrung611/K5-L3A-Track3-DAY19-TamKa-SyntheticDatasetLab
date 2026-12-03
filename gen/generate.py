"""Sinh k lượt cho mỗi task → data/generations*.jsonl. Owner: C · tuanhieu1162004-hub.

Chạy cả nhóm song song, mỗi người một key, CÙNG provider + model + temperature + k:
  A:  python -m gen.generate --k 4 --shard 1/3
  B:  python -m gen.generate --k 4 --shard 2/3
  C:  python -m gen.generate --k 4 --shard 3/3
rồi C ghép:  python -m gen.generate --merge 3

Resume được: chạy lại sẽ bỏ qua (task_id, sample_idx) đã có output, thử lại các lượt có error.
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from common.contracts import Generation, Task
from common.jsonl import append_jsonl, read_jsonl, write_jsonl
from common.paths import GENERATIONS, TASKS, generations_shard
from env.prompt import PROMPT_VERSION, render_prompt
from gen.build_dataset import latest_generations, validate_run_metadata
from gen.llm import MockLLM, get_client


def parse_shard(spec: str | None) -> tuple[int, int] | None:
    """'2/3' → (2, 3). None → không chia shard."""
    if not spec:
        return None
    try:
        i, n = (int(x) for x in spec.split("/"))
    except ValueError:
        raise SystemExit(f"--shard {spec}: phải là i/n") from None
    if not 1 <= i <= n:
        raise SystemExit(f"--shard {spec}: phải là i/n với 1 ≤ i ≤ n")
    return i, n


def select_shard(tasks: list[Task], shard: tuple[int, int] | None) -> list[Task]:
    """Chia theo vị trí trong tasks.jsonl: task thứ j thuộc shard (j % n) + 1. Ba người chia giống hệt nhau."""
    if shard is None:
        return tasks
    i, n = shard
    return [t for j, t in enumerate(tasks) if j % n == i - 1]


def sample_seed(task_id: str, sample_idx: int) -> int:
    """Seed cố định cho mỗi lượt, để ghi lại được và chạy lại cùng tham số."""
    return int(task_id.lstrip("t")) * 1000 + sample_idx


def merge_shards(total: int) -> int:
    """Ghép generations.1ofN … NofN → generations.jsonl, sort theo (task_id, sample_idx)."""
    rows = []
    seen = set()
    for i in range(1, total + 1):
        path = generations_shard(i, total)
        if not path.is_file():
            raise SystemExit(f"Thiếu shard {path}")
        shard_rows = latest_generations(read_jsonl(path))
        keys = {(r["task_id"], r["sample_idx"]) for r in shard_rows}
        if seen & keys:
            raise SystemExit(f"Shard {path} trùng lượt với shard khác")
        seen.update(keys)
        rows.extend(shard_rows)
    validate_run_metadata(rows)
    return write_jsonl(GENERATIONS, latest_generations(rows))


def generate(tasks: list[Task], *, k: int, temperature: float, sleep_s: float, mock: bool, out_path: Path) -> None:
    """Ghi từng lượt ngay khi hoàn tất để có thể tiếp tục sau khi dừng."""
    client = get_client(mock)
    sends_temperature = isinstance(client, MockLLM) or client.sends_temperature
    existing = latest_generations(read_jsonl(out_path))
    metadata = (client.cfg.provider, client.cfg.model, temperature, PROMPT_VERSION)
    validate_run_metadata(existing, expected=metadata)
    task_ids = {task["task_id"] for task in tasks}
    if any(row["task_id"] not in task_ids or row["sample_idx"] >= k for row in existing):
        raise SystemExit(f"{out_path} có lượt ngoài phạm vi đã chọn. Dùng file mới cho lần chạy này.")
    done = {(r["task_id"], r["sample_idx"]) for r in existing if r["output"] is not None and r["error"] is None}
    if not tasks:
        write_jsonl(out_path, [])
    total = len(tasks) * k
    completed = len(done)
    errors = 0
    for task in tasks:
        prompt = render_prompt(task)
        for idx in range(k):
            task_id = task["task_id"]
            if (task_id, idx) in done:
                continue
            seed = sample_seed(task_id, idx)
            options = {"task": task} if isinstance(client, MockLLM) else {}
            result = client.complete(prompt, temperature=temperature, seed=seed, **options)
            row: Generation = {
                "task_id": task_id,
                "sample_idx": idx,
                "provider": client.cfg.provider,
                "model": client.cfg.model,
                "temperature": temperature,
                "seed": seed,
                "output": result.text,
                "error": result.error,
                "latency_s": result.latency_s,
                "usage": result.usage,
                "created_at": datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
            }
            append_jsonl(out_path, {**row, "prompt_version": PROMPT_VERSION, "temperature_sent": sends_temperature})
            completed += 1
            errors += result.error is not None
            if sleep_s and completed < total:
                time.sleep(sleep_s)
    print(f"generate: {completed}/{total} lượt, {errors} lỗi API trong lần chạy này → {out_path}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Sinh output của model cho data/tasks.jsonl")
    ap.add_argument("--k", type=int, default=4, help="số lượt mỗi task")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--sleep", type=float, default=0.0, help="giây nghỉ giữa các request (tránh 429)")
    ap.add_argument("--limit", type=int, default=None, help="chỉ chạy N task đầu (pilot)")
    ap.add_argument("--task-ids", nargs="+", help="chỉ chạy các task theo thứ tự ID truyền vào")
    ap.add_argument("--shard", default=None, help="i/n, vd 2/3")
    ap.add_argument("--merge", type=int, default=None, metavar="N", help="ghép N shard thành generations.jsonl rồi thoát")
    ap.add_argument("--mock", action="store_true", help="dùng MockLLM, không cần key")
    ap.add_argument("--output", type=Path, help="file JSONL riêng cho lần chạy không chia shard")
    args = ap.parse_args(argv)

    if args.output is not None and (args.shard or args.merge is not None):
        ap.error("--output dùng cho lần chạy không chia shard")

    if args.merge is not None:
        if args.merge < 1:
            ap.error("--merge phải là số dương")
        print(f"merge: {merge_shards(args.merge)} dòng → {GENERATIONS}")
        return

    if args.k < 1 or args.sleep < 0 or (args.limit is not None and args.limit < 1):
        ap.error("--k và --limit phải dương, --sleep phải không âm")
    if args.task_ids and (args.limit is not None or args.shard):
        ap.error("--task-ids dùng cho lần chạy riêng, không dùng chung với --limit hay --shard")

    tasks: list[Task] = read_jsonl(TASKS)
    if not tasks:
        raise SystemExit(f"Chưa có {TASKS}: chạy python -m env.tasks trước")
    if args.task_ids:
        by_id = {task["task_id"]: task for task in tasks}
        if len(set(args.task_ids)) != len(args.task_ids) or any(task_id not in by_id for task_id in args.task_ids):
            ap.error("--task-ids phải là các ID khác nhau và có trong tasks.jsonl")
        tasks = [by_id[task_id] for task_id in args.task_ids]
    if args.limit:
        tasks = tasks[: args.limit]
    shard = parse_shard(args.shard)
    tasks = select_shard(tasks, shard)
    out = generations_shard(*shard) if shard else (args.output or GENERATIONS)
    generate(tasks, k=args.k, temperature=args.temperature, sleep_s=args.sleep, mock=args.mock, out_path=out)


if __name__ == "__main__":
    main()
