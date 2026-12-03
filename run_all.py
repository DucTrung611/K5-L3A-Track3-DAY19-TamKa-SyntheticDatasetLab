"""Chạy end-to-end. Owner: A · DucTrung611.

  python run_all.py --mock                 # kiểm pipeline, không cần key
  python run_all.py --k 4                  # sinh thật (provider/model trong .env)
  python run_all.py --from-generations     # chấm lại từ data/generations.jsonl, không gọi API

Bước nào chưa code xong sẽ báo TODO của ai thay vì crash khó đọc.
"""
from __future__ import annotations

import argparse
import sys
import time


def step(name: str, fn, *args) -> None:
    t0 = time.time()
    print(f"\n== {name}")
    try:
        fn(*args)
    except NotImplementedError as e:
        print(f"   chưa làm: {e}")
        sys.exit(2)
    print(f"   xong sau {time.time() - t0:.1f}s")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mock", action="store_true", help="dùng MockLLM, không cần key")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--sleep", type=float, default=0.0)
    ap.add_argument("--limit", type=int, default=None, help="chỉ chạy N task đầu")
    ap.add_argument("--from-generations", action="store_true", help="bỏ qua bước sinh, chấm lại output đã lưu")
    ap.add_argument("--skip-redteam", action="store_true")
    args = ap.parse_args()

    from env import db, tasks
    from gen import build_dataset, generate
    from verifier import redteam

    step("1/5 snapshot DB (A)", db.main, [])
    if not args.from_generations:
        step("2/5 task (A)", tasks.main, [])
        gen_argv = ["--k", str(args.k), "--temperature", str(args.temperature), "--sleep", str(args.sleep)]
        if args.limit:
            gen_argv += ["--limit", str(args.limit)]
        if args.mock:
            gen_argv.append("--mock")
        step("3/5 sinh output (C)", generate.main, gen_argv)
    else:
        print("\n== 2–3/5 bỏ qua: dùng data/tasks.jsonl + data/generations.jsonl đã lưu")
    step("4/5 chấm + lọc + thống kê (C, verifier của B)", build_dataset.main, [])
    if not args.skip_redteam:
        step("5/5 red team (B)", redteam.main, [])


if __name__ == "__main__":
    main()
