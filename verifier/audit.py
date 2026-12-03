"""Audit tay 30 verdict. Owner: A + B.

  python -m verifier.audit sample     # chọn 30 lượt (seed 19) → data/audit.jsonl, giữ nhãn đã chấm
  python -m verifier.audit summary    # so nhãn người chấm với verifier → dataset/audit_summary.json

Cách chọn: lấy toàn bộ lượt của bộ nộp (data/verdicts.jsonl) nếu ≤ 30, rồi lấp phần còn lại từ các lần
chạy đối chiếu (data/<tên>/verdicts.jsonl): mọi lượt FAIL trước, sau đó lượt PASS ngẫu nhiên theo seed.

Người chấm điền vào từng dòng:
  audit_passed  true/false: SQL có trả lời ĐÚNG câu hỏi không (đọc câu hỏi + SQL, không nhìn reference)
  reviewer      tên người chấm
  note          lý do ngắn
Mỗi dòng ghi cả verdict v2 (chỉ 3 snapshot công khai) và verdict hiện tại để thấy audit đã đổi được gì.
"""
from __future__ import annotations

import argparse
import random
from collections import Counter

from common.jsonl import read_jsonl, write_json, write_jsonl
from common.paths import AUDIT, DATA_DIR, DATASET_DIR, GENERATIONS, TASKS, VERDICTS
from verifier.verify import VERIFIER_VERSION, verify

N_AUDIT = 30
SEED = 19
SUBMISSION = "submission"
SUMMARY = DATASET_DIR / "audit_summary.json"


def _run_files(run: str):
    if run == SUBMISSION:
        return GENERATIONS, VERDICTS
    return DATA_DIR / run / "generations.jsonl", DATA_DIR / run / "verdicts.jsonl"


def _other_runs() -> list[str]:
    return sorted(p.parent.name for p in DATA_DIR.glob("*/verdicts.jsonl") if p.parent.name != "mock")


def _load(run: str) -> tuple[dict, dict]:
    gens_path, verdicts_path = _run_files(run)
    gens = {(r["task_id"], r["sample_idx"]): r for r in read_jsonl(gens_path)}
    verdicts = {(v["task_id"], v["sample_idx"]): v for v in read_jsonl(verdicts_path)}
    return gens, verdicts


def _select(n: int, seed: int) -> list[tuple[str, str, int]]:
    rng = random.Random(seed)
    _, sub = _load(SUBMISSION)
    picked = [(SUBMISSION, *k) for k in sorted(sub)][:n]
    for run in _other_runs():
        if len(picked) >= n:
            break
        _, verdicts = _load(run)
        fails = sorted(k for k, v in verdicts.items() if not v["passed"])
        passes = sorted(k for k, v in verdicts.items() if v["passed"])
        rng.shuffle(passes)
        for k in fails + passes:
            if len(picked) >= n:
                break
            picked.append((run, *k))
    return picked


def _refresh(row: dict, tasks: dict, cache: dict) -> dict:
    """Điền lại thông tin task + verdict hiện tại (sau mỗi lần chấm lại pool) cho một dòng audit."""
    run, key = row["run"], (row["task_id"], row["sample_idx"])
    if run not in cache:
        cache[run] = _load(run)
    gens, verdicts = cache[run]
    gen, verdict, task = gens[key], verdicts[key], tasks[row["task_id"]]
    v2 = verify(task, gen["output"], heldout_seeds=()) if gen["error"] is None else verdict
    return {
        "run": run, "task_id": key[0], "sample_idx": key[1], "model": gen["model"],
        "difficulty": task["difficulty"], "question": task["question"], "sql": verdict["sql"],
        "verifier_v2_passed": v2["passed"],
        "verifier_passed": verdict["passed"], "verifier_reason": verdict["reason"],
        "verifier_version": verdict["verifier_version"],
        "audit_passed": row.get("audit_passed"), "reviewer": row.get("reviewer"), "note": row.get("note", ""),
    }


def sample(n: int = N_AUDIT, seed: int = SEED) -> list[dict]:
    tasks = {t["task_id"]: t for t in read_jsonl(TASKS)}
    old = {(r.get("run"), r["task_id"], r["sample_idx"]): r for r in read_jsonl(AUDIT)}
    cache: dict = {}
    rows = []
    for run, task_id, idx in _select(n, seed):
        base = old.get((run, task_id, idx), {"run": run, "task_id": task_id, "sample_idx": idx})
        rows.append(_refresh(base, tasks, cache))
    write_jsonl(AUDIT, rows)
    return rows


def summarize() -> dict:
    tasks = {t["task_id"]: t for t in read_jsonl(TASKS)}
    cache: dict = {}
    rows = [_refresh(r, tasks, cache) for r in read_jsonl(AUDIT)]
    write_jsonl(AUDIT, rows)
    reviewed = [r for r in rows if isinstance(r["audit_passed"], bool)]

    def mismatches(field: str) -> list[dict]:
        return [
            {"run": r["run"], "task_id": r["task_id"], "sample_idx": r["sample_idx"],
             "audit_passed": r["audit_passed"], field: r[field], "note": r["note"]}
            for r in reviewed if r["audit_passed"] != r[field]
        ]

    current, old_v2 = mismatches("verifier_passed"), mismatches("verifier_v2_passed")
    return {
        "verifier_version": VERIFIER_VERSION,
        "selection": f"toàn bộ bộ nộp + lấp đến {N_AUDIT} từ lần chạy đối chiếu (FAIL trước, PASS theo seed {SEED})",
        "n": len(rows),
        "n_reviewed": len(reviewed),
        "by_run": dict(Counter(r["run"] for r in rows)),
        "reviewers": dict(Counter(r["reviewer"] for r in reviewed)),
        "audit_pass": sum(r["audit_passed"] for r in reviewed),
        "n_agree": len(reviewed) - len(current),
        "disagreements": current,
        "n_agree_v2": len(reviewed) - len(old_v2),
        "disagreements_v2": old_v2,
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["sample", "summary"])
    args = ap.parse_args(argv)
    if args.command == "sample":
        rows = sample()
        print(f"audit: {len(rows)} dòng → {AUDIT}; {sum(isinstance(r['audit_passed'], bool) for r in rows)} dòng đã có nhãn")
        return
    if not AUDIT.exists():
        print(f"audit: chưa có {AUDIT}, chạy `python -m verifier.audit sample` rồi chấm tay")
        return
    summary = summarize()
    write_json(SUMMARY, summary)
    print(f"audit ({summary['verifier_version']}): đồng ý {summary['n_agree']}/{summary['n_reviewed']} "
          f"(v2: {summary['n_agree_v2']}/{summary['n_reviewed']}), "
          f"đã chấm {summary['n_reviewed']}/{summary['n']} → {SUMMARY}")


if __name__ == "__main__":
    main()
