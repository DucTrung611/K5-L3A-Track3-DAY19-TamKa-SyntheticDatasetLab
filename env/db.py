"""DB bán hàng giả lập theo seed. Owner: A · DucTrung611.

SCHEMA_SQL là hợp đồng: prompt (A), verifier (B) và test đều dựa vào nó.
Đổi schema thì báo cả nhóm.

Chạy:  python -m env.db      → sinh 3 snapshot vào data/db/
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from common.contracts import SNAPSHOT_SEEDS
from common.paths import snapshot_db

SCHEMA_SQL = """\
CREATE TABLE customers (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    city        TEXT NOT NULL,
    joined_date TEXT NOT NULL            -- 'YYYY-MM-DD'
);
CREATE TABLE products (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL,
    category TEXT NOT NULL,
    price    REAL NOT NULL
);
CREATE TABLE orders (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date  TEXT NOT NULL,           -- 'YYYY-MM-DD'
    status      TEXT NOT NULL            -- một giá trị trong STATUSES
);
CREATE TABLE order_items (
    order_id   INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    qty        INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    PRIMARY KEY (order_id, product_id)
);
"""

# Từ vựng dùng chung cho dữ liệu và template câu hỏi
CITIES = ["Hà Nội", "Hồ Chí Minh", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Huế"]
CATEGORIES = ["Điện thoại", "Laptop", "Phụ kiện", "Gia dụng", "Sách", "Thời trang"]
STATUSES = ["pending", "paid", "shipped", "delivered", "cancelled"]
YEAR = 2025

N_CUSTOMERS = 50
N_PRODUCTS = 30
N_ORDERS = 300


def make_db(seed: int, path: Path) -> Path:
    """Tạo file SQLite tại `path` với SCHEMA_SQL và dữ liệu giả sinh từ random.Random(seed).

    Cùng seed → cùng file (deterministic). Ghi đè nếu đã có.

    TODO(A):
    - rng = random.Random(seed); KHÔNG dùng random toàn cục
    - sinh N_CUSTOMERS khách (city trong CITIES), N_PRODUCTS sản phẩm (category trong CATEGORIES),
      N_ORDERS đơn trong năm YEAR, mỗi đơn 1–4 dòng order_items
    - phân bố không đều giữa các city/category để snapshot khác nhau cho đáp án khác nhau
    - KHÔNG tạo bảng nào ngoài 4 bảng trong SCHEMA_SQL (checklist red team #7)
    """
    raise NotImplementedError("TODO(A): env.db.make_db")


def ensure_snapshots(seeds: tuple[int, ...] = SNAPSHOT_SEEDS, force: bool = False) -> list[Path]:
    """Sinh các snapshot còn thiếu. Trả về danh sách đường dẫn."""
    paths = []
    for seed in seeds:
        path = snapshot_db(seed)
        if force or not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            make_db(seed, path)
        paths.append(path)
    return paths


def connect_readonly(path: Path) -> sqlite3.Connection:
    """Mở DB chỉ đọc. Verifier của B có thể dùng lại, hoặc tự làm chặt hơn."""
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only = ON")
    return con


def main(argv: list[str] | None = None) -> None:
    for p in ensure_snapshots(force=True):
        print(f"snapshot: {p}")


if __name__ == "__main__":
    main()
