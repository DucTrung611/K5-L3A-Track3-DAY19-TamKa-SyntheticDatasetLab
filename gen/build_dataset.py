"""Chấm toàn bộ generations → lọc → dedupe → dataset/ + stats.json. Owner: C · tuanhieu1162004-hub.

Không gọi API: chạy lại bao nhiêu lần cũng được (vd sau khi B vá verifier lên v2).
Chạy:  python -m gen.build_dataset
"""
from __future__ import annotations

import argparse
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from common.contracts import DIFFICULTIES, Generation, Task
from common.jsonl import read_jsonl, write_json, write_jsonl
from common.paths import GENERATIONS, KEPT, PAIRS, REJECTED, STATS, TASKS, TASKS_DROPPED, VERDICTS
from env.prompt import PROMPT_VERSION, render_prompt
from verifier.verify import VERIFIER_VERSION, verify

REJECTED_PER_REASON = 3
QUOTED_SQL = re.compile(r'''('(?:''|[^'])*'|"(?:""|[^"])*"|`(?:``|[^`])*`|\[[^\]]*\])''')


def validate_run_metadata(rows: list[Generation], expected: tuple | None = None) -> tuple | None:
    for row in rows:
        metadata = (row["provider"], row["model"], row["temperature"], row.get("prompt_version", "p1"))
        if expected is None:
            expected = metadata
        elif metadata != expected:
            raise SystemExit("Dữ liệu có cấu hình khác nhau. Hãy dùng file riêng cho mỗi provider/model/temperature/prompt.")
    return expected


def latest_generations(rows: list[Generation]) -> list[Generation]:
    """Mỗi (task_id, sample_idx) giữ bản ghi cuối cùng trong file (bản resume mới nhất)."""
    latest: dict[tuple[str, int], Generation] = {}
    for r in rows:
        latest[(r["task_id"], r["sample_idx"])] = r
    return [latest[k] for k in sorted(latest)]


def normalize_sql(sql: str) -> str:
    """Chuẩn hoá khoảng trắng và hoa thường bên ngoài chuỗi được quote."""
    parts = QUOTED_SQL.split(sql.strip().rstrip(";").strip())
    return "".join(part if i % 2 else re.sub(r"\s+", " ", part.lower()) for i, part in enumerate(parts))


def verify_all(tasks: dict[str, Task], gens: list[Generation]) -> list[dict]:
    """Chấm output, ghi riêng lỗi API để loại khỏi mẫu số pass rate."""
    verdicts = []
    for row in gens:
        task_id = row["task_id"]
        if task_id not in tasks:
            raise SystemExit(f"Generation tham chiếu task không có trong tasks.jsonl: {task_id}")
        if row["error"] is not None or row["output"] is None:
            verdict = {
                "passed": False, "reason": "api_error", "sql": None,
                "detail": row["error"] or "API không trả output", "verifier_version": VERIFIER_VERSION,
            }
        else:
            verdict = verify(tasks[task_id], row["output"])
        verdicts.append({"task_id": task_id, "sample_idx": row["sample_idx"], "model": row["model"], **verdict})
    return verdicts


def select_kept(tasks: dict[str, Task], verdicts: list[dict]) -> list[dict]:
    """Giữ SQL PASS đầu tiên cho mỗi khoá dedupe trong một task."""
    kept = []
    seen = set()
    for verdict in verdicts:
        if not verdict["passed"]:
            continue
        task_id, sql = verdict["task_id"], verdict["sql"]
        key = (task_id, normalize_sql(sql))
        if key in seen:
            continue
        seen.add(key)
        task = tasks[task_id]
        kept.append({
            "task_id": task_id, "question": task["question"], "difficulty": task["difficulty"],
            "sql": sql, "model": verdict["model"], "verifier_version": verdict["verifier_version"],
        })
    return kept


def select_rejected(verdicts: list[dict], gens: list[Generation]) -> list[dict]:
    """Lấy mẫu FAIL theo từng lý do, với seed cố định."""
    groups = defaultdict(list)
    for verdict in verdicts:
        if not verdict["passed"] and verdict["reason"] != "api_error":
            groups[verdict["reason"]].append(verdict)
    outputs = {(row["task_id"], row["sample_idx"]): row["output"] for row in gens}
    rng = random.Random(19)
    samples = []
    for reason, group in sorted(groups.items()):
        for verdict in rng.sample(group, min(len(group), REJECTED_PER_REASON)):
            key = verdict["task_id"], verdict["sample_idx"]
            samples.append({
                "task_id": key[0], "sample_idx": key[1], "reason": reason,
                "detail": verdict["detail"], "output": outputs[key],
            })
    return samples


def select_pairs(tasks: dict[str, Task], gens: list[Generation], verdicts: list[dict]) -> list[dict]:
    """Lấy một cặp PASS/FAIL có nội dung cho mỗi task có cả hai verdict."""
    outputs = {(row["task_id"], row["sample_idx"]): row["output"] for row in gens}
    by_task = defaultdict(dict)
    for row in verdicts:
        task_id = row["task_id"]
        output = outputs[(task_id, row["sample_idx"])]
        if row["reason"] != "api_error" and output and output.strip():
            by_task[task_id].setdefault(row["passed"], output)
    return [
        {"prompt": render_prompt(tasks[task_id]), "chosen": outcomes[True], "rejected": outcomes[False]}
        for task_id, outcomes in sorted(by_task.items())
        if True in outcomes and False in outcomes
    ]


def compute_stats(tasks: dict[str, Task], gens: list[Generation], verdicts: list[dict], kept: list[dict]) -> dict:
    """Tính tỷ lệ trên các lượt đã chấm và ghi số lượt thiếu riêng."""
    metadata = validate_run_metadata(gens)
    provider, model, temperature, prompt_version = metadata or (None, None, None, PROMPT_VERSION)
    reasons = Counter(row["reason"] for row in verdicts)
    judged_by_task = defaultdict(list)
    judged_by_difficulty = {difficulty: [] for difficulty in DIFFICULTIES}
    for verdict in verdicts:
        if verdict["reason"] == "api_error":
            continue
        task_id = verdict["task_id"]
        judged_by_task[task_id].append(verdict["passed"])
        judged_by_difficulty[tasks[task_id]["difficulty"]].append(verdict["passed"])

    def rate(passed: int, judged: int) -> float | None:
        return passed / judged if judged else None

    n_pass = sum(sum(results) for results in judged_by_task.values())
    n_judged = len(verdicts) - reasons["api_error"]
    n_tasks = len({row["task_id"] for row in gens})
    token_counts = []
    for row in gens:
        usage = row["usage"] or {}
        if type(usage.get("total_tokens")) is int:
            token_counts.append(usage["total_tokens"])
        elif all(type(usage.get(field)) is int for field in ("prompt_tokens", "completion_tokens")):
            token_counts.append(usage["prompt_tokens"] + usage["completion_tokens"])
    return {
        "n_tasks": n_tasks,
        "n_tasks_available": len(tasks),
        "k": max((row["sample_idx"] + 1 for row in gens), default=0),
        "n_generations": len(gens),
        "n_api_error": reasons["api_error"],
        "n_judged": n_judged,
        "n_pass": n_pass,
        "pass_rate": rate(n_pass, n_judged),
        "pass_rate_by_difficulty": {
            difficulty: {"n_pass": sum(results), "n_judged": len(results), "pass_rate": rate(sum(results), len(results))}
            for difficulty, results in judged_by_difficulty.items()
        },
        "tasks_any_pass": sum(any(results) for results in judged_by_task.values()),
        "tasks_mixed": sum(any(results) and not all(results) for results in judged_by_task.values()),
        "tasks_all_pass": sum(all(results) for results in judged_by_task.values()),
        "tasks_all_fail": sum(not any(results) for results in judged_by_task.values()),
        "tasks_unjudged": n_tasks - len(judged_by_task),
        "reasons": dict(reasons),
        "n_dedup_removed": n_pass - len(kept),
        "n_kept": len(kept),
        "provider": provider,
        "model": model,
        "temperature": temperature if all(row.get("temperature_sent", True) for row in gens) else None,
        "requested_temperature": temperature,
        "verifier_version": VERIFIER_VERSION,
        "prompt_version": prompt_version,
        "date": max((row["created_at"][:10] for row in gens), default=None),
        "total_tokens": sum(token_counts) if token_counts else None,
        "n_generations_with_token_usage": len(token_counts),
        "total_latency_s": round(sum(row["latency_s"] for row in gens), 3),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Chấm + lọc + thống kê, không gọi API")
    parser.add_argument("--generations", type=Path, default=GENERATIONS)
    parser.add_argument("--output-dir", type=Path, default=STATS.parent)
    parser.add_argument("--verdicts", type=Path, default=VERDICTS)
    parser.add_argument("--pairs", action="store_true", help="xuất thêm pairs.jsonl cho DPO")
    args = parser.parse_args(argv)
    destinations = [args.verdicts, *(args.output_dir / p.name for p in (KEPT, REJECTED, STATS))]
    pair_path = args.output_dir / PAIRS.name
    if args.pairs:
        destinations.append(pair_path)
    resolved = [p.resolve() for p in destinations]
    if len(set(resolved)) != len(resolved) or set(resolved) & {p.resolve() for p in (args.generations, TASKS, TASKS_DROPPED)}:
        parser.error("Đường dẫn output phải khác nhau và không được ghi đè đầu vào")
    tasks = {t["task_id"]: t for t in read_jsonl(TASKS)}
    gens = latest_generations(read_jsonl(args.generations))
    if not gens:
        raise SystemExit(f"Chưa có lượt sinh trong {args.generations}")

    validate_run_metadata(gens)
    verdicts = verify_all(tasks, gens)
    kept = select_kept(tasks, verdicts)
    samples = select_rejected(verdicts, gens)
    stats = compute_stats(tasks, gens, verdicts, kept)
    stats["n_tasks_dropped"] = len(read_jsonl(TASKS_DROPPED)) if TASKS_DROPPED.exists() else None
    verdict_path, kept_path, rejected_path, stats_path = destinations[:4]
    if args.pairs:
        pairs = select_pairs(tasks, gens, verdicts)
        stats["n_pairs"] = write_jsonl(pair_path, pairs)
    write_jsonl(verdict_path, verdicts)
    write_jsonl(kept_path, kept)
    write_jsonl(rejected_path, samples)
    write_json(stats_path, stats)
    print(f"dataset: {len(gens)} lượt → {stats.get('n_pass')} PASS → giữ {len(kept)} · lý do: {dict(Counter(v['reason'] for v in verdicts))}")


if __name__ == "__main__":
    main()
