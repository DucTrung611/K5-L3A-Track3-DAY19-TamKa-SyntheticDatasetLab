"""Chạy end-to-end. Owner: A · DucTrung611.

  python run_all.py --mock                 # kiểm pipeline, không cần key → data/mock/, dataset/mock/
  python run_all.py --from-generations     # chấm lại TOÀN POOL đã lưu bằng verifier hiện tại, không gọi API
  python run_all.py --k 4                  # sinh thật (provider/model trong .env) → data/, dataset/

Bộ nộp nằm ở data/ + dataset/ (thư mục gốc). Lần chạy đối chiếu nằm ở data/<tên>/ + dataset/<tên>/.
--from-generations chấm lại bộ nộp và mọi thư mục con data/<tên>/generations.jsonl (trừ mock).
Bước nào chưa code xong sẽ báo TODO của ai thay vì crash khó đọc.
"""
from __future__ import annotations

import argparse
import sys
import time

from common.paths import DATA_DIR, DATASET_DIR, GENERATIONS, VERDICTS

MOCK_NAME = "mock"


def step(name: str, fn, *args) -> None:
    t0 = time.time()
    print(f"\n== {name}")
    try:
        fn(*args)
    except NotImplementedError as e:
        print(f"   chưa làm: {e}")
        sys.exit(2)
    print(f"   xong sau {time.time() - t0:.1f}s")


def build_args(name: str | None) -> list[str]:
    """Tham số build_dataset cho bộ nộp (name=None) hoặc một lần chạy trong thư mục con."""
    if name is None:
        return ["--pairs"]  # cặp DPO chỉ xuất cho bộ nộp
    gens = DATA_DIR / name / "generations.jsonl"
    return ["--generations", str(gens), "--verdicts", str(DATA_DIR / name / "verdicts.jsonl"),
            "--output-dir", str(DATASET_DIR / name)]


def saved_runs() -> list[str]:
    """Các lần chạy đối chiếu đã lưu: data/<tên>/generations.jsonl, bỏ qua mock."""
    return sorted(p.parent.name for p in DATA_DIR.glob("*/generations.jsonl") if p.parent.name != MOCK_NAME)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mock", action="store_true", help="dùng MockLLM, không cần key; ghi vào data/mock/")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--sleep", type=float, default=0.0)
    ap.add_argument("--limit", type=int, default=None, help="chỉ chạy N task đầu")
    ap.add_argument("--from-generations", action="store_true", help="bỏ qua bước sinh, chấm lại output đã lưu")
    ap.add_argument("--skip-redteam", action="store_true")
    args = ap.parse_args()
    if args.mock and args.from_generations:
        ap.error("--mock và --from-generations không dùng chung")

    from env import db, tasks
    from gen import build_dataset, generate
    from verifier import audit, redteam

    step("1/6 snapshot DB (A)", db.main, [])
    if args.from_generations:
        print(f"\n== 2–3/6 bỏ qua: dùng data/tasks.jsonl + {GENERATIONS.name} đã lưu")
        step("4/6 chấm lại bộ nộp (C, verifier của B)", build_dataset.main, build_args(None))
        for name in saved_runs():
            step(f"4/6 chấm lại lần chạy đối chiếu data/{name}/", build_dataset.main, build_args(name))
    else:
        step("2/6 task (A)", tasks.main, [])
        gen_argv = ["--k", str(args.k), "--temperature", str(args.temperature), "--sleep", str(args.sleep)]
        if args.limit:
            gen_argv += ["--limit", str(args.limit)]
        if args.mock:
            gen_argv += ["--mock", "--output", str(DATA_DIR / MOCK_NAME / "generations.jsonl")]
        step("3/6 sinh output (C)", generate.main, gen_argv)
        step("4/6 chấm + lọc + thống kê (C, verifier của B)", build_dataset.main,
             build_args(MOCK_NAME if args.mock else None))
    if not args.skip_redteam:
        step("5/6 red team (B)", redteam.main, [])
    if not args.mock:
        step("6/6 tóm tắt audit tay (A + B)", audit.main, ["summary"])
    else:
        print(f"\n== 6/6 bỏ qua audit: mock không có verdict thật ({VERDICTS.name} của bộ nộp giữ nguyên)")


if __name__ == "__main__":
    main()
