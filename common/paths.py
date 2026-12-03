"""Mọi đường dẫn file của dự án nằm ở đây. Không hardcode đường dẫn ở chỗ khác. (FROZEN)"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# data/: output trung gian, commit lên để người khác chấm lại được
DATA_DIR = ROOT / "data"
DB_DIR = DATA_DIR / "db"                      # các snapshot SQLite: sinh lại được, KHÔNG commit
TASKS = DATA_DIR / "tasks.jsonl"              # A ghi
TASKS_DROPPED = DATA_DIR / "tasks_dropped.jsonl"  # A ghi: task bị loại + lý do
GENERATIONS = DATA_DIR / "generations.jsonl"  # C ghi (file đã ghép từ các shard)
VERDICTS = DATA_DIR / "verdicts.jsonl"        # C ghi (chạy verifier của B)
AUDIT = DATA_DIR / "audit.jsonl"              # A + B ghi: chấm tay 30 verdict

# dataset/: sản phẩm nộp
DATASET_DIR = ROOT / "dataset"
KEPT = DATASET_DIR / "kept.jsonl"
REJECTED = DATASET_DIR / "rejected_samples.jsonl"
PAIRS = DATASET_DIR / "pairs.jsonl"           # tuỳ chọn: cặp DPO
STATS = DATASET_DIR / "stats.json"
REDTEAM_REPORT = DATASET_DIR / "redteam_report.json"


def generations_shard(index: int, total: int) -> Path:
    """File output của một shard, vd data/generations.1of3.jsonl. index đếm từ 1."""
    return DATA_DIR / f"generations.{index}of{total}.jsonl"


def snapshot_db(seed: int) -> Path:
    """File SQLite của snapshot sinh từ seed."""
    return DB_DIR / f"shop_{seed}.db"
