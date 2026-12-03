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

from common.contracts import Task
from common.jsonl import read_jsonl, write_jsonl
from common.paths import GENERATIONS, TASKS, generations_shard


def parse_shard(spec: str | None) -> tuple[int, int] | None:
    """'2/3' → (2, 3). None → không chia shard."""
    if not spec:
        return None
    i, n = (int(x) for x in spec.split("/"))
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
    for i in range(1, total + 1):
        rows += read_jsonl(generations_shard(i, total))
    rows.sort(key=lambda r: (r["task_id"], r["sample_idx"]))
    return write_jsonl(GENERATIONS, rows)


def generate(tasks: list[Task], *, k: int, temperature: float, sleep_s: float, mock: bool, out_path) -> None:
    """TODO(C):
    client = gen.llm.get_client(mock)
    done = {(r["task_id"], r["sample_idx"]) for r in read_jsonl(out_path) if r.get("output") is not None}
    for task in tasks, for idx in range(k): bỏ qua nếu đã done
        prompt = env.prompt.render_prompt(task)
        c = client.complete(prompt, temperature=temperature, seed=sample_seed(...))   (MockLLM: thêm task=task)
        append_jsonl(out_path, Generation{...})   ← đủ field theo common.contracts.Generation, KHÔNG có key
        time.sleep(sleep_s)
    in tiến độ: i/N, số lỗi API
    Lưu ý: khi resume, bản cũ có error vẫn nằm trong file → lúc ghép/đọc giữ bản mới nhất cho mỗi (task_id, sample_idx).
    """
    raise NotImplementedError("TODO(C): gen.generate.generate")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Sinh output của model cho data/tasks.jsonl")
    ap.add_argument("--k", type=int, default=4, help="số lượt mỗi task")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--sleep", type=float, default=0.0, help="giây nghỉ giữa các request (tránh 429)")
    ap.add_argument("--limit", type=int, default=None, help="chỉ chạy N task đầu (pilot)")
    ap.add_argument("--shard", default=None, help="i/n, vd 2/3")
    ap.add_argument("--merge", type=int, default=None, metavar="N", help="ghép N shard thành generations.jsonl rồi thoát")
    ap.add_argument("--mock", action="store_true", help="dùng MockLLM, không cần key")
    args = ap.parse_args(argv)

    if args.merge:
        print(f"merge: {merge_shards(args.merge)} dòng → {GENERATIONS}")
        return

    tasks: list[Task] = read_jsonl(TASKS)
    if not tasks:
        raise SystemExit(f"Chưa có {TASKS}: chạy python -m env.tasks trước")
    if args.limit:
        tasks = tasks[: args.limit]
    shard = parse_shard(args.shard)
    tasks = select_shard(tasks, shard)
    out = generations_shard(*shard) if shard else GENERATIONS
    generate(tasks, k=args.k, temperature=args.temperature, sleep_s=args.sleep, mock=args.mock, out_path=out)


if __name__ == "__main__":
    main()
