"""DB bán hàng giả lập theo seed. Owner: A · DucTrung611.

SCHEMA_SQL là hợp đồng: prompt (A), verifier (B) và test đều dựa vào nó.
Đổi schema thì báo cả nhóm.

Chạy:  python -m env.db      → sinh 3 snapshot vào data/db/
"""
from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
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
    price    REAL NOT NULL                -- giá niêm yết, nghìn đồng
);
CREATE TABLE orders (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date  TEXT NOT NULL,           -- 'YYYY-MM-DD'
    status      TEXT NOT NULL            -- 'pending' | 'paid' | 'shipped' | 'delivered' | 'cancelled'
);
CREATE TABLE order_items (
    order_id   INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    qty        INTEGER NOT NULL,
    unit_price REAL NOT NULL,            -- giá bán thực tế (có thể đã giảm giá)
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


SURNAMES = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ"]
GIVEN = ["An", "Bình", "Chi", "Dũng", "Giang", "Hà", "Hải", "Hùng", "Khoa", "Lan", "Linh", "Long",
         "Mai", "Minh", "Nam", "Ngọc", "Phong", "Quân", "Sơn", "Thảo", "Trang", "Trung", "Tuấn", "Vy"]
# giá niêm yết theo nghìn đồng: (min, max) cho mỗi danh mục
PRICE_RANGE = {"Điện thoại": (2000, 30000), "Laptop": (8000, 45000), "Phụ kiện": (50, 1500),
               "Gia dụng": (200, 8000), "Sách": (40, 400), "Thời trang": (100, 2000)}
PRODUCT_WORDS = ["Pro", "Lite", "Max", "Mini", "Plus", "Air", "Neo", "Prime", "One", "Zen"]


def _weights(rng, n: int) -> list[float]:
    """Trọng số ngẫu nhiên: mỗi snapshot có phân bố city/category riêng (lệch vừa phải)."""
    return [rng.uniform(0.3, 1.7) for _ in range(n)]


def _date(rng, start: date, end: date) -> str:
    return (start + timedelta(days=rng.randrange((end - start).days + 1))).isoformat()


def make_db(seed: int, path: Path) -> Path:
    """Tạo file SQLite tại `path` với SCHEMA_SQL và dữ liệu giả sinh từ random.Random(seed).

    Cùng seed → cùng dữ liệu (deterministic). Ghi đè nếu đã có.
    Chỉ có 4 bảng trong SCHEMA_SQL, không có bảng đáp án nào (checklist red team #7).
    """
    rng = random.Random(seed)
    city_w = _weights(rng, len(CITIES))
    cat_w = _weights(rng, len(CATEGORIES))
    status_w = [rng.uniform(0.5, 1.5) * w for w in (0.6, 1.0, 1.0, 3.0, 0.8)]  # delivered chiếm nhiều nhất

    customers = []
    for cid in range(1, N_CUSTOMERS + 1):
        name = f"{rng.choice(SURNAMES)} {rng.choice(GIVEN)} {cid:02d}"  # hậu tố id → tên không trùng
        # 12 khách đầu: mỗi city 2 người → city nào cũng có mặt ở mọi snapshot
        city = CITIES[(cid - 1) // 2] if cid <= 2 * len(CITIES) else rng.choices(CITIES, city_w)[0]
        customers.append((cid, name, city, _date(rng, date(2023, 1, 1), date(YEAR, 6, 30))))

    products, used = [], set()
    for pid in range(1, N_PRODUCTS + 1):
        cat = CATEGORIES[(pid - 1) // 2] if pid <= 2 * len(CATEGORIES) else rng.choices(CATEGORIES, cat_w)[0]
        while True:
            name = f"{cat} {rng.choice(PRODUCT_WORDS)} {rng.randint(1, 99)}"
            if name not in used:
                used.add(name)
                break
        lo, hi = PRICE_RANGE[cat]
        products.append((pid, name, cat, float(round(rng.uniform(lo, hi) / 10) * 10)))

    orders, items = [], []
    # một số khách không bao giờ đặt hàng (để có câu hỏi "chưa từng đặt đơn")
    active = rng.sample(range(1, N_CUSTOMERS + 1), k=int(N_CUSTOMERS * rng.uniform(0.7, 0.9)))
    for oid in range(1, N_ORDERS + 1):
        status = rng.choices(STATUSES, status_w)[0]
        orders.append((oid, rng.choice(active), _date(rng, date(YEAR, 1, 1), date(YEAR, 12, 31)), status))
        for pid in rng.sample(range(1, N_PRODUCTS + 1), k=rng.choices([1, 2, 3, 4], [5, 3, 2, 1])[0]):
            price = products[pid - 1][3]
            discount = rng.choice([1.0, 1.0, 1.0, 0.95, 0.9, 0.8])  # unit_price có thể thấp hơn giá niêm yết
            items.append((oid, pid, rng.choices([1, 2, 3, 4, 5], [6, 3, 2, 1, 1])[0], round(price * discount, 2)))

    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    try:
        con.executescript(SCHEMA_SQL)
        con.executemany("INSERT INTO customers VALUES (?,?,?,?)", customers)
        con.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
        con.executemany("INSERT INTO orders VALUES (?,?,?,?)", orders)
        con.executemany("INSERT INTO order_items VALUES (?,?,?,?)", items)
        con.commit()
    finally:
        con.close()
    return path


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
