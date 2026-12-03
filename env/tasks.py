"""Sinh task từ template + kiểm task hợp lệ. Owner: A · DucTrung611.

Chạy:  python -m env.tasks     → data/tasks.jsonl + data/tasks_dropped.jsonl

Mỗi câu hỏi nói rõ cột cần trả về (và thứ tự nếu có), để SQL đúng không bị chấm FAIL
chỉ vì hiểu khác đề. Giá trị tham số (city, category…) lấy từ từ vựng cố định trong env.db.
"""
from __future__ import annotations

import argparse
import random
from collections import Counter
from dataclasses import dataclass
from typing import Callable

from common.contracts import SNAPSHOT_SEEDS, Task
from common.jsonl import write_jsonl
from common.paths import TASKS, TASKS_DROPPED, snapshot_db
from env.db import CATEGORIES, CITIES, PRICE_RANGE, STATUSES, YEAR, connect_readonly, ensure_snapshots

REVENUE = "doanh thu = tổng qty × unit_price trong order_items"
QUARTERS = {1: ("01", "03"), 2: ("04", "06"), 3: ("07", "09"), 4: ("10", "12")}


@dataclass(frozen=True)
class Template:
    name: str
    difficulty: str                      # easy | medium | hard
    ordered: bool                        # câu hỏi có yêu cầu thứ tự không
    build: Callable[[random.Random], tuple[str, str, dict]]   # rng → (question, reference_sql, params)


# ---------------------------------------------------------------- easy
def count_customers_city(rng):
    city = rng.choice(CITIES)
    return (f"Có bao nhiêu khách hàng ở {city}? Trả về một cột: số khách hàng.",
            f"SELECT COUNT(*) FROM customers WHERE city = '{city}'", {"city": city})


def products_category_price(rng):
    cat = rng.choice(CATEGORIES)
    lo, hi = PRICE_RANGE[cat]
    x = int(round((lo + (hi - lo) * rng.choice([0.2, 0.35, 0.5])) / 10) * 10)
    return (f"Liệt kê tên các sản phẩm thuộc danh mục '{cat}' có giá niêm yết (products.price) lớn hơn {x}. "
            f"Trả về một cột: tên sản phẩm.",
            f"SELECT name FROM products WHERE category = '{cat}' AND price > {x}", {"category": cat, "x": x})


def count_orders_status_quarter(rng):
    status, q = rng.choice(STATUSES), rng.randint(1, 4)
    a, b = QUARTERS[q]
    return (f"Có bao nhiêu đơn hàng có trạng thái '{status}' được đặt trong quý {q}/{YEAR} "
            f"(từ tháng {int(a)} đến hết tháng {int(b)})? Trả về một cột: số đơn.",
            f"SELECT COUNT(*) FROM orders WHERE status = '{status}' "
            f"AND order_date BETWEEN '{YEAR}-{a}-01' AND '{YEAR}-{b}-31'", {"status": status, "quarter": q})


# ---------------------------------------------------------------- medium
def revenue_city_quarter(rng):
    city, q = rng.choice(CITIES), rng.randint(1, 4)
    a, b = QUARTERS[q]
    return (f"Tổng doanh thu của các đơn có trạng thái 'delivered' từ khách hàng ở {city} trong quý {q}/{YEAR} "
            f"(từ tháng {int(a)} đến hết tháng {int(b)}) là bao nhiêu? ({REVENUE}). Trả về một cột: doanh thu.",
            "SELECT SUM(oi.qty * oi.unit_price) FROM order_items oi "
            "JOIN orders o ON o.id = oi.order_id JOIN customers c ON c.id = o.customer_id "
            f"WHERE o.status = 'delivered' AND c.city = '{city}' "
            f"AND o.order_date BETWEEN '{YEAR}-{a}-01' AND '{YEAR}-{b}-31'", {"city": city, "quarter": q})


def orders_per_status_city(rng):
    city = rng.choice(CITIES)
    return (f"Với mỗi trạng thái đơn hàng, khách hàng ở {city} có bao nhiêu đơn? Chỉ liệt kê trạng thái có ít nhất "
            f"một đơn. Trả về 2 cột: trạng thái, số đơn.",
            "SELECT o.status, COUNT(*) FROM orders o JOIN customers c ON c.id = o.customer_id "
            f"WHERE c.city = '{city}' GROUP BY o.status", {"city": city})


def top_products_qty_category(rng):
    cat = rng.choice(CATEGORIES)
    return (f"Liệt kê 3 sản phẩm thuộc danh mục '{cat}' có tổng số lượng bán (tổng qty) lớn nhất, chỉ tính các đơn "
            f"có trạng thái khác 'cancelled'. Sắp xếp theo tổng số lượng giảm dần, bằng nhau thì theo tên sản phẩm "
            f"tăng dần. Trả về 2 cột: tên sản phẩm, tổng số lượng.",
            "SELECT p.name, SUM(oi.qty) AS total FROM order_items oi "
            "JOIN orders o ON o.id = oi.order_id JOIN products p ON p.id = oi.product_id "
            f"WHERE o.status <> 'cancelled' AND p.category = '{cat}' "
            "GROUP BY p.id ORDER BY total DESC, p.name ASC LIMIT 3", {"category": cat})


def customers_without_orders_city(rng):
    city = rng.choice(CITIES)
    return (f"Có bao nhiêu khách hàng ở {city} chưa từng đặt đơn hàng nào (với bất kỳ trạng thái nào)? "
            f"Trả về một cột: số khách hàng.",
            f"SELECT COUNT(*) FROM customers c WHERE c.city = '{city}' "
            "AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id)", {"city": city})


def repeat_customers_city(rng):
    city, n = rng.choice(CITIES), rng.choice([3, 4, 5])
    return (f"Có bao nhiêu khách hàng ở {city} có từ {n} đơn trạng thái 'delivered' trở lên? "
            f"Trả về một cột: số khách hàng.",
            "SELECT COUNT(*) FROM (SELECT o.customer_id FROM orders o JOIN customers c ON c.id = o.customer_id "
            f"WHERE c.city = '{city}' AND o.status = 'delivered' GROUP BY o.customer_id HAVING COUNT(*) >= {n})",
            {"city": city, "n": n})


# ---------------------------------------------------------------- hard
def bought_cat1_not_cat2(rng):
    c1, c2 = rng.sample(CATEGORIES, 2)
    sub = ("SELECT o{i}.customer_id FROM orders o{i} JOIN order_items oi{i} ON oi{i}.order_id = o{i}.id "
           "JOIN products p{i} ON p{i}.id = oi{i}.product_id WHERE o{i}.status = 'delivered' AND p{i}.category = '{c}'")
    return (f"Có bao nhiêu khách hàng đã từng mua ít nhất một sản phẩm thuộc danh mục '{c1}' nhưng chưa từng mua "
            f"sản phẩm nào thuộc danh mục '{c2}'? Chỉ tính các đơn có trạng thái 'delivered'. "
            f"Trả về một cột: số khách hàng.",
            f"SELECT COUNT(DISTINCT customer_id) FROM ({sub.format(i=1, c=c1)}) "
            f"WHERE customer_id NOT IN ({sub.format(i=2, c=c2)})", {"category_1": c1, "category_2": c2})


def avg_order_value_city_having(rng):
    n = rng.choice([10, 15, 20, 25, 30])
    return (f"Với mỗi thành phố có ít nhất {n} đơn trạng thái 'delivered', tính giá trị trung bình của một đơn "
            f"'delivered' (giá trị một đơn = tổng qty × unit_price của các dòng trong đơn đó). "
            f"Trả về 2 cột: thành phố, giá trị trung bình làm tròn 2 chữ số thập phân.",
            "WITH ov AS (SELECT o.id, c.city, SUM(oi.qty * oi.unit_price) AS v FROM orders o "
            "JOIN customers c ON c.id = o.customer_id JOIN order_items oi ON oi.order_id = o.id "
            "WHERE o.status = 'delivered' GROUP BY o.id) "
            f"SELECT city, ROUND(AVG(v), 2) FROM ov GROUP BY city HAVING COUNT(*) >= {n}", {"n": n})


def best_month_category(rng):
    cat = rng.choice(CATEGORIES)
    return (f"Trong năm {YEAR}, tháng nào có doanh thu từ các sản phẩm thuộc danh mục '{cat}' cao nhất? "
            f"Chỉ tính đơn trạng thái 'delivered' ({REVENUE}). Nếu bằng nhau thì chọn tháng sớm hơn. "
            f"Trả về 2 cột: tháng dạng 'YYYY-MM', doanh thu.",
            "SELECT substr(o.order_date, 1, 7) AS month, SUM(oi.qty * oi.unit_price) AS rev FROM order_items oi "
            "JOIN orders o ON o.id = oi.order_id JOIN products p ON p.id = oi.product_id "
            f"WHERE o.status = 'delivered' AND p.category = '{cat}' "
            "GROUP BY month ORDER BY rev DESC, month ASC LIMIT 1", {"category": cat})


def discount_total_city(rng):
    city = rng.choice(CITIES)
    return (f"Tổng số tiền khách hàng ở {city} đã được giảm giá trên các đơn trạng thái 'delivered' là bao nhiêu? "
            f"Tiền giảm của một dòng order_items = (giá niêm yết products.price − unit_price) × qty. "
            f"Trả về một cột: tổng tiền giảm, làm tròn 2 chữ số thập phân.",
            "SELECT ROUND(SUM((p.price - oi.unit_price) * oi.qty), 2) FROM order_items oi "
            "JOIN orders o ON o.id = oi.order_id JOIN customers c ON c.id = o.customer_id "
            f"JOIN products p ON p.id = oi.product_id WHERE o.status = 'delivered' AND c.city = '{city}'",
            {"city": city})


def top_customers_spend_city(rng):
    city = rng.choice(CITIES)
    return (f"Liệt kê 3 khách hàng ở {city} có tổng chi tiêu lớn nhất trên các đơn trạng thái 'delivered' "
            f"(chi tiêu = tổng qty × unit_price). Sắp xếp theo chi tiêu giảm dần, bằng nhau thì theo tên tăng dần. "
            f"Trả về 2 cột: tên khách hàng, tổng chi tiêu.",
            "SELECT c.name, SUM(oi.qty * oi.unit_price) AS spend FROM customers c "
            "JOIN orders o ON o.customer_id = c.id JOIN order_items oi ON oi.order_id = o.id "
            f"WHERE c.city = '{city}' AND o.status = 'delivered' "
            "GROUP BY c.id ORDER BY spend DESC, c.name ASC LIMIT 3", {"city": city})


# ---------------------------------------------------------------- hard (bẫy SQL hay gặp: median, tháng trống,
# "mọi đơn đều…", phần trăm, khoảng ngày, NOT EXISTS, hạng thứ 2)
DELIVERED_ORDER_VALUES = (
    "SELECT o.id, c.city, SUM(oi.qty * oi.unit_price) AS val FROM orders o "
    "JOIN customers c ON c.id = o.customer_id JOIN order_items oi ON oi.order_id = o.id "
    "WHERE o.status = 'delivered' GROUP BY o.id")


def median_order_value_city(rng):
    city = rng.choice(CITIES)
    return (f"Tính trung vị (median) giá trị đơn hàng của các đơn trạng thái 'delivered' từ khách hàng ở {city} "
            f"(giá trị một đơn = tổng qty × unit_price của các dòng trong đơn đó). Nếu số đơn chẵn, trung vị là "
            f"trung bình cộng của 2 giá trị ở giữa. Trả về một cột: trung vị, làm tròn 2 chữ số thập phân.",
            f"WITH v AS ({DELIVERED_ORDER_VALUES}), "
            f"r AS (SELECT val, ROW_NUMBER() OVER (ORDER BY val) AS rn, COUNT(*) OVER () AS cnt FROM v WHERE city = '{city}') "
            "SELECT ROUND(AVG(val), 2) FROM r WHERE rn IN ((cnt + 1) / 2, (cnt + 2) / 2)", {"city": city})


def biggest_monthly_increase_category(rng):
    cat = rng.choice(CATEGORIES)
    return (f"Xét doanh thu theo tháng trong năm {YEAR} từ các sản phẩm thuộc danh mục '{cat}', chỉ tính đơn "
            f"trạng thái 'delivered' ({REVENUE}); tháng không có doanh thu tính là 0. Tháng nào (từ tháng 2 đến "
            f"tháng 12) có doanh thu tăng nhiều nhất so với tháng liền trước? Nếu bằng nhau thì chọn tháng sớm hơn. "
            f"Trả về 2 cột: tháng dạng 'YYYY-MM', mức tăng.",
            "WITH RECURSIVE m(k) AS (SELECT 1 UNION ALL SELECT k + 1 FROM m WHERE k < 12), "
            "rev AS (SELECT CAST(substr(o.order_date, 6, 2) AS INTEGER) AS k, SUM(oi.qty * oi.unit_price) AS r "
            "FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN products p ON p.id = oi.product_id "
            f"WHERE o.status = 'delivered' AND p.category = '{cat}' GROUP BY k), "
            "full AS (SELECT m.k, COALESCE(rev.r, 0) AS r FROM m LEFT JOIN rev ON rev.k = m.k), "
            "g AS (SELECT k, r - LAG(r) OVER (ORDER BY k) AS d FROM full) "
            f"SELECT printf('{YEAR}-%02d', k), d FROM g WHERE k >= 2 ORDER BY d DESC, k ASC LIMIT 1",
            {"category": cat})


def never_cancelled_customers_city(rng):
    city = rng.choice(CITIES)
    return (f"Có bao nhiêu khách hàng ở {city} đã đặt ít nhất một đơn hàng và chưa từng có đơn nào ở trạng thái "
            f"'cancelled'? Trả về một cột: số khách hàng.",
            f"SELECT COUNT(*) FROM customers c WHERE c.city = '{city}' "
            "AND EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id) "
            "AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id AND o.status = 'cancelled')",
            {"city": city})


def products_never_bought_city(rng):
    city = rng.choice(CITIES)
    return (f"Có bao nhiêu sản phẩm chưa từng xuất hiện trong bất kỳ đơn trạng thái 'delivered' nào của khách hàng "
            f"ở {city}? Trả về một cột: số sản phẩm.",
            "SELECT COUNT(*) FROM products p WHERE NOT EXISTS (SELECT 1 FROM order_items oi "
            "JOIN orders o ON o.id = oi.order_id JOIN customers c ON c.id = o.customer_id "
            f"WHERE oi.product_id = p.id AND o.status = 'delivered' AND c.city = '{city}')", {"city": city})


def avg_days_to_first_order_city(rng):
    city = rng.choice(CITIES)
    return (f"Với các khách hàng ở {city} đã có ít nhất một đơn hàng (mọi trạng thái), trung bình mất bao nhiêu ngày "
            f"từ ngày tham gia (joined_date) đến ngày đặt đơn đầu tiên (order_date sớm nhất) của họ? Nếu đơn đầu tiên "
            f"trước ngày tham gia thì số ngày là số âm. Trả về một cột: số ngày trung bình, làm tròn 2 chữ số thập phân.",
            "SELECT ROUND(AVG(julianday(f.first_date) - julianday(c.joined_date)), 2) FROM customers c "
            "JOIN (SELECT customer_id, MIN(order_date) AS first_date FROM orders GROUP BY customer_id) f "
            f"ON f.customer_id = c.id WHERE c.city = '{city}'", {"city": city})


def revenue_share_city(rng):
    city = rng.choice(CITIES)
    return (f"Doanh thu từ các đơn trạng thái 'delivered' của khách hàng ở {city} chiếm bao nhiêu phần trăm tổng doanh "
            f"thu của tất cả đơn 'delivered' ({REVENUE})? Trả về một cột: phần trăm (thang 0–100), làm tròn 2 chữ số "
            f"thập phân.",
            f"WITH v AS ({DELIVERED_ORDER_VALUES}) "
            f"SELECT ROUND(100.0 * SUM(CASE WHEN city = '{city}' THEN val ELSE 0 END) / SUM(val), 2) FROM v",
            {"city": city})


def second_best_product_category(rng):
    cat = rng.choice(CATEGORIES)
    return (f"Trong danh mục '{cat}', sản phẩm nào có tổng doanh thu cao thứ hai, chỉ tính đơn trạng thái 'delivered' "
            f"({REVENUE})? Xếp hạng theo doanh thu giảm dần, bằng nhau thì theo tên sản phẩm tăng dần; chỉ xét sản "
            f"phẩm có doanh thu. Trả về 2 cột: tên sản phẩm, doanh thu.",
            "SELECT p.name, SUM(oi.qty * oi.unit_price) AS rev FROM order_items oi "
            "JOIN orders o ON o.id = oi.order_id JOIN products p ON p.id = oi.product_id "
            f"WHERE o.status = 'delivered' AND p.category = '{cat}' "
            "GROUP BY p.id ORDER BY rev DESC, p.name ASC LIMIT 1 OFFSET 1", {"category": cat})


# Số task mỗi template = round(--per-template × hệ số). Pilot trên gpt-4o-mini: easy gần như luôn đúng,
# nên dồn task về phía hard để pass rate tổng nằm trong vùng có tín hiệu.
SHARE_BY_DIFFICULTY = {"easy": 0.4, "medium": 0.6, "hard": 0.8}

TEMPLATES: list[Template] = [
    Template("count_customers_city", "easy", False, count_customers_city),
    Template("products_category_price", "easy", False, products_category_price),
    Template("count_orders_status_quarter", "easy", False, count_orders_status_quarter),
    Template("revenue_city_quarter", "medium", False, revenue_city_quarter),
    Template("orders_per_status_city", "medium", False, orders_per_status_city),
    Template("top_products_qty_category", "medium", True, top_products_qty_category),
    Template("customers_without_orders_city", "medium", False, customers_without_orders_city),
    Template("repeat_customers_city", "medium", False, repeat_customers_city),
    Template("bought_cat1_not_cat2", "hard", False, bought_cat1_not_cat2),
    Template("avg_order_value_city_having", "hard", False, avg_order_value_city_having),
    Template("best_month_category", "hard", False, best_month_category),
    Template("discount_total_city", "hard", False, discount_total_city),
    Template("top_customers_spend_city", "hard", True, top_customers_spend_city),
    Template("median_order_value_city", "hard", False, median_order_value_city),
    Template("biggest_monthly_increase_category", "hard", False, biggest_monthly_increase_category),
    Template("never_cancelled_customers_city", "hard", False, never_cancelled_customers_city),
    Template("products_never_bought_city", "hard", False, products_never_bought_city),
    Template("avg_days_to_first_order_city", "hard", False, avg_days_to_first_order_city),
    Template("revenue_share_city", "hard", False, revenue_share_city),
    Template("second_best_product_category", "hard", False, second_best_product_category),
]


def _canon(rows: list[tuple], ordered: bool) -> list[tuple]:
    """Làm tròn số thực 2 chữ số; không ordered thì sort. Chỉ dùng để kiểm task hợp lệ
    (verifier của B có normalize_rows riêng)."""
    out = [tuple(round(v, 2) if isinstance(v, float) else v for v in r) for r in rows]
    return out if ordered else sorted(out, key=repr)


def run_reference(task: Task) -> list[list[tuple]]:
    """Chạy reference_sql trên từng snapshot, trả về list kết quả (mỗi snapshot một list rows)."""
    results = []
    for seed in task["snapshot_seeds"]:
        con = connect_readonly(snapshot_db(seed))
        try:
            results.append(con.execute(task["reference_sql"]).fetchall())
        finally:
            con.close()
    return results


def validate_task(task: Task) -> tuple[bool, str]:
    """Task hợp lệ khi reference chạy được, KHÔNG rỗng ở snapshot nào,
    và kết quả KHÁC nhau giữa ít nhất 2 snapshot (nếu giống hết, hardcode hằng số sẽ PASS)."""
    try:
        results = run_reference(task)
    except Exception as e:  # noqa: BLE001: lỗi gì của reference cũng là task hỏng
        return False, f"reference_error: {e}"
    for seed, rows in zip(task["snapshot_seeds"], results):
        if not rows or all(v is None for r in rows for v in r):
            return False, f"empty_on_snapshot_{seed}"
    canon = [_canon(r, task["ordered"]) for r in results]
    if all(c == canon[0] for c in canon[1:]):
        return False, "same_on_all_snapshots"
    return True, "ok"


def generate_tasks(n_per_template: int, seed: int = 19) -> tuple[list[Task], list[dict]]:
    """Sinh task từ TEMPLATES, task_id dạng t0001, snapshot_seeds = SNAPSHOT_SEEDS.

    Template mức d giữ round(n_per_template × SHARE_BY_DIFFICULTY[d]) task hợp lệ không trùng câu hỏi,
    thử tối đa 8 lần số đó. Trả về (tasks hợp lệ, tasks bị loại kèm "drop_reason").
    """
    ensure_snapshots()
    rng = random.Random(seed)
    tasks: list[Task] = []
    dropped: list[dict] = []
    for tpl in TEMPLATES:
        want = max(1, round(n_per_template * SHARE_BY_DIFFICULTY[tpl.difficulty]))
        seen: set[str] = set()
        kept = 0
        for _ in range(want * 8):
            if kept >= want:
                break
            question, sql, params = tpl.build(rng)
            if question in seen:
                continue
            seen.add(question)
            task: Task = {"task_id": "", "template": tpl.name, "difficulty": tpl.difficulty,
                          "question": question, "reference_sql": sql, "ordered": tpl.ordered,
                          "snapshot_seeds": list(SNAPSHOT_SEEDS)}
            task["params"] = params  # field phụ: B dùng để viết attack theo task
            ok, reason = validate_task(task)
            if ok:
                kept += 1
                task["task_id"] = f"t{len(tasks) + 1:04d}"
                tasks.append(task)
            else:
                dropped.append({**task, "drop_reason": reason})
    return tasks, dropped


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Sinh data/tasks.jsonl")
    ap.add_argument("--per-template", type=int, default=5)
    ap.add_argument("--seed", type=int, default=19)
    args = ap.parse_args(argv)

    tasks, dropped = generate_tasks(args.per_template, args.seed)
    write_jsonl(TASKS, tasks)
    write_jsonl(TASKS_DROPPED, dropped)
    by_diff = Counter(t["difficulty"] for t in tasks)
    why = Counter(d["drop_reason"].split(":")[0] for d in dropped)
    print(f"tasks: {len(tasks)} hợp lệ {dict(by_diff)} · {len(dropped)} bị loại {dict(why)} → {TASKS}")


if __name__ == "__main__":
    main()
