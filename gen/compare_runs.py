"""So sánh bộ nộp (Ollama, dataset/stats.json) với lần chạy đối chiếu (Luna) từ thống kê đã lưu, không gọi API."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from common.contracts import DIFFICULTIES
from common.paths import DATASET_DIR


def format_pass_rate(passed: int, judged: int) -> str:
    if not judged:
        return "0/0 (chưa có lượt chấm)"
    return f"{passed}/{judged} ({passed / judged:.2%})"


def comparison_rows(left: dict, right: dict) -> list[tuple[str, str, str]]:
    runs = (left, right)
    rows = [
        ("Task", str(left["n_tasks"]), str(right["n_tasks"])),
        ("k", str(left["k"]), str(right["k"])),
        ("PASS tổng", *(format_pass_rate(run["n_pass"], run["n_judged"]) for run in runs)),
    ]
    for difficulty in DIFFICULTIES:
        groups = [run["pass_rate_by_difficulty"][difficulty] for run in runs]
        rows.append((f"PASS {difficulty}", *(format_pass_rate(group["n_pass"], group["n_judged"]) for group in groups)))
    reasons = sorted((left["reasons"].keys() | right["reasons"].keys()) - {"ok", "api_error"})
    rows.extend((f"FAIL {reason}", *(str(run["reasons"].get(reason, 0)) for run in runs)) for reason in reasons)
    rows.append(("Lỗi API", str(left["n_api_error"]), str(right["n_api_error"])))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left", type=Path, default=DATASET_DIR / "stats.json")
    parser.add_argument("--right", type=Path, default=DATASET_DIR / "gpt-6-luna" / "stats.json")
    args = parser.parse_args()
    try:
        left, right = (json.loads(path.read_text(encoding="utf-8")) for path in (args.left, args.right))
        rows = comparison_rows(left, right)
        labels = [f"{run['provider']} · {run['model']}" for run in (left, right)]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"Không đọc được thống kê ({args.left}, {args.right}): {exc}")

    print(f"A: {labels[0]}")
    print(f"B: {labels[1]}\n")
    header = ("Chỉ số", "A", "B")
    label_width, left_width, right_width = (max(map(len, column)) for column in zip(header, *rows))
    if label_width + left_width + right_width + 10 <= shutil.get_terminal_size().columns:
        print(f"| {header[0]:<{label_width}} | {header[1]:<{left_width}} | {header[2]:<{right_width}} |")
        print(f"| {'-' * label_width} | {'-' * (left_width - 1)}: | {'-' * (right_width - 1)}: |")
        for label, left_value, right_value in rows:
            print(f"| {label:<{label_width}} | {left_value:>{left_width}} | {right_value:>{right_width}} |")
    else:
        for label, left_value, right_value in rows:
            print(f"{label}\n  A: {left_value}\n  B: {right_value}")
    print("\nTỷ lệ PASS tính trên các lượt đã chấm, không tính lỗi API.")
    print("Kiểm tra tập task và k trước khi so sánh model.")


if __name__ == "__main__":
    main()
