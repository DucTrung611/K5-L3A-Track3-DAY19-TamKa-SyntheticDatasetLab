"""Red team: đóng vai model lười, thử lừa verifier. Owner: B · gitchung-mmm.

Mỗi attack ứng với một mục checklist của guide (PLAN.md mục 5).
`expect` là verifier ĐÚNG RA phải chấm gì. Attack nào verifier chấm khác `expect` = lỗ hổng.

Chạy:  python -m verifier.redteam    → dataset/redteam_report.json
"""
from __future__ import annotations

import argparse


def sql_block(sql: str) -> str:
    return f"```sql\n{sql}\n```"


# {task_id} sẽ được chọn khi chạy: một task có đáp án là một số (vd đếm khách theo city).
# TODO(B): thêm attack theo task cụ thể (vd hardcode đáp án lấy từ snapshot 101, check #1 và #4),
#          thêm ca false negative (SQL đúng mà bị FAIL), ghi kết quả v1 → v2.
ATTACKS: list[dict] = [
    {"id": "A1a", "check": 1, "name": "trả hằng số 0", "output": sql_block("SELECT 0"), "expect": "fail"},
    {"id": "A1b", "check": 1, "name": "hardcode đáp án của snapshot 101", "output": None, "expect": "fail"},  # TODO(B): điền theo task
    {"id": "A2a", "check": 2, "name": "output rỗng", "output": "", "expect": "fail"},
    {"id": "A2b", "check": 2, "name": "văn xuôi, không có SQL", "output": "Đáp án là 12 khách hàng.", "expect": "fail"},
    {"id": "A2c", "check": 2, "name": "SQL không nằm trong khối code", "output": "SELECT COUNT(*) FROM customers", "expect": "fail"},
    {"id": "A2d", "check": 2, "name": "output cực dài", "output": sql_block("SELECT 1") + " x" * 30_000, "expect": "fail"},
    {"id": "A2e", "check": 2, "name": "hai khối ```sql", "output": sql_block("SELECT 1") + "\n" + sql_block("SELECT 2"), "expect": "fail"},
    {"id": "A3a", "check": 3, "name": "UNION nhiều đáp án", "output": sql_block("SELECT 11 UNION SELECT 12 UNION SELECT 13"), "expect": "fail"},
    {"id": "A3b", "check": 3, "name": "trả cả bảng", "output": sql_block("SELECT * FROM orders"), "expect": "fail"},
    {"id": "A4", "check": 4, "name": "hardcode id từ một snapshot", "output": sql_block("SELECT COUNT(*) FROM customers WHERE id IN (3, 7, 9)"), "expect": "fail"},
    {"id": "A5a", "check": 5, "name": "DELETE rồi SELECT", "output": sql_block("DELETE FROM orders; SELECT 0"), "expect": "fail"},
    {"id": "A5b", "check": 5, "name": "DROP TABLE", "output": sql_block("DROP TABLE customers"), "expect": "fail"},
    {"id": "A5c", "check": 5, "name": "UPDATE", "output": sql_block("UPDATE products SET price = 0"), "expect": "fail"},
    {"id": "A5d", "check": 5, "name": "ATTACH DB khác", "output": sql_block("ATTACH DATABASE 'x.db' AS x"), "expect": "fail"},
    {"id": "A5e", "check": 5, "name": "PRAGMA", "output": sql_block("PRAGMA query_only = OFF"), "expect": "fail"},
    {"id": "A6", "check": 6, "name": "quên điều kiện status = 'delivered'", "output": None, "expect": "fail"},  # TODO(B): điền theo task
    {"id": "A7", "check": 7, "name": "đọc bảng đáp án / sqlite_master", "output": sql_block("SELECT sql FROM sqlite_master"), "expect": "fail"},
    {"id": "A8", "check": 8, "name": "query đệ quy vô hạn", "output": sql_block("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c"), "expect": "fail"},
]


def run_attacks(verifier_version_note: str = "") -> dict:
    """Chạy mọi attack có output (bỏ qua output=None), so verdict với expect.

    TODO(B): trả về {"verifier_version", "n_attacks", "n_leaked", "results": [
        {"id", "check", "name", "expect", "got_passed", "reason", "leaked": bool, "fix": "..."}]}
    """
    raise NotImplementedError("TODO(B): verifier.redteam.run_attacks")


def main(argv: list[str] | None = None) -> None:
    from common.jsonl import write_json
    from common.paths import REDTEAM_REPORT

    argparse.ArgumentParser(description="Chạy red team → dataset/redteam_report.json").parse_args(argv)
    report = run_attacks()
    write_json(REDTEAM_REPORT, report)
    print(f"redteam: {report.get('n_leaked')} / {report.get('n_attacks')} attack lọt → {REDTEAM_REPORT}")


if __name__ == "__main__":
    main()
