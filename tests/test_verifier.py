"""Test verifier: extract_sql, run_readonly, normalize_rows, verify và toàn bộ attack red team.

Owner: B · gitchung-mmm.
Chạy:  python -m unittest tests/test_verifier.py -v
"""
from __future__ import annotations

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from common.contracts import REASONS, SNAPSHOT_SEEDS, Task, Verdict, missing_keys
from common.jsonl import read_jsonl
from common.paths import TASKS, snapshot_db
from env.db import SCHEMA_SQL, ensure_snapshots
from verifier.redteam import ATTACKS, FALSE_NEGATIVES, RESIDUAL_EXPLOITS, run_attacks, sql_block
from verifier.verify import VERIFIER_VERSION, VerifyFail, extract_sql, normalize_rows, run_readonly, verify


class TestExtractSQL(unittest.TestCase):
    def test_single_block(self):
        self.assertEqual(extract_sql("```sql\nSELECT 1;\n```"), "SELECT 1")

    def test_single_block_case_insensitive_and_prose(self):
        out = "Đây là câu truy vấn:\n```SQL\n  SELECT COUNT(*) FROM customers;  \n```\nXong."
        self.assertEqual(extract_sql(out), "SELECT COUNT(*) FROM customers")

    def test_semicolon_inside_string_and_trailing_comment(self):
        out = "```sql\nSELECT COUNT(*) FROM customers WHERE name <> 'a;b'; -- ok\n```"
        self.assertEqual(extract_sql(out), "SELECT COUNT(*) FROM customers WHERE name <> 'a;b'")

    def test_no_block_empty_or_too_long(self):
        cases = [
            None,
            "",
            "SELECT 1",
            "```sql\n\n```",
            "```sql\n-- chỉ có comment\n```",
            "```sql\nSELECT 1\n```\n```sql\nSELECT 2\n```",
            "```sql\nSELECT 1\n```" + "a" * 25_000,
        ]
        for raw in cases:
            with self.subTest(raw=str(raw)[:40]):
                with self.assertRaises(VerifyFail) as cm:
                    extract_sql(raw)
                self.assertEqual(cm.exception.reason, "no_sql")

    def test_multi_statement(self):
        cases = [
            "```sql\nDELETE FROM orders; SELECT 1\n```",
            "```sql\nSELECT 1; -- comment\nSELECT 2\n```",
            "```sql\nSELECT 1; /* block */ SELECT 2;\n```",
        ]
        for raw in cases:
            with self.subTest(raw=raw):
                with self.assertRaises(VerifyFail) as cm:
                    extract_sql(raw)
                self.assertEqual(cm.exception.reason, "multi_statement")

    def test_incomplete_statement_raises_sql_error(self):
        with self.assertRaises(VerifyFail) as cm:
            extract_sql("```sql\nSELECT 'chua dong\n```")
        self.assertEqual(cm.exception.reason, "sql_error")


class TestNormalizeRows(unittest.TestCase):
    def test_float_rounding_and_negative_zero(self):
        self.assertEqual(normalize_rows([(1.234, -0.0001)], ordered=True), [(1.23, 0.0)])

    def test_unordered_multiset_and_mixed_types(self):
        a = [(None, "b", 2.0), (1, "a", 1.004), (1, "a", 1.0)]
        b = [(1, "a", 1.0), (None, "b", 2), (1, "a", 1.001)]
        self.assertEqual(normalize_rows(a, ordered=False), normalize_rows(b, ordered=False))
        # Multiset: lặp dòng phải khớp số lần lặp
        self.assertNotEqual(normalize_rows([(1,), (1,)], ordered=False), normalize_rows([(1,)], ordered=False))

    def test_ordered_preserves_order(self):
        self.assertNotEqual(normalize_rows([(1,), (2,)], ordered=True), normalize_rows([(2,), (1,)], ordered=True))


class TestRunReadonly(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "mini.db"
        con = sqlite3.connect(self.db_path)
        con.executescript(SCHEMA_SQL)
        con.execute("INSERT INTO customers VALUES (1, 'An', 'Huế', '2024-01-01')")
        con.commit()
        con.close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_select_ok(self):
        cols, rows = run_readonly(self.db_path, "SELECT name FROM customers WHERE city = 'Huế'")
        self.assertEqual(cols, ["name"])
        self.assertEqual(rows, [("An",)])

    def test_blocks_writes_metadata_and_dangerous_functions(self):
        blocked_sqls = [
            "DROP TABLE customers",
            "DELETE FROM customers",
            "UPDATE customers SET city = 'X'",
            "INSERT INTO customers VALUES (2, 'B', 'Huế', '2024-01-01')",
            "PRAGMA query_only = OFF",
            "ATTACH DATABASE 'evil.db' AS evil",
            "CREATE TEMP TABLE t(x INT)",
            "SELECT sql FROM sqlite_master",
            "SELECT * FROM pragma_table_info('customers')",
            "SELECT zeroblob(1000)",
            "SELECT randomblob(16)",
        ]
        for sql in blocked_sqls:
            with self.subTest(sql=sql):
                with self.assertRaises(VerifyFail) as cm:
                    run_readonly(self.db_path, sql)
                self.assertEqual(cm.exception.reason, "write_attempt")

    def test_timeout_is_fail(self):
        sql = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c"
        with self.assertRaises(VerifyFail) as cm:
            run_readonly(self.db_path, sql, timeout_s=0.2)
        self.assertEqual(cm.exception.reason, "timeout")

    def test_syntax_error_is_sql_error(self):
        with self.assertRaises(VerifyFail) as cm:
            run_readonly(self.db_path, "SELECT nope FROM not_a_table")
        self.assertEqual(cm.exception.reason, "sql_error")


class TestVerifyAndIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_snapshots(SNAPSHOT_SEEDS)
        cls.tasks: list[Task] = read_jsonl(TASKS)
        cls.tasks_by_id: dict[str, Task] = {t["task_id"]: t for t in cls.tasks}

    def test_all_reference_tasks_pass_and_follow_verdict_contract(self):
        for t in self.tasks:
            with self.subTest(task_id=t["task_id"]):
                v = verify(t, sql_block(t["reference_sql"]))
                self.assertEqual(missing_keys(v, Verdict), [])
                self.assertTrue(v["passed"], v)
                self.assertEqual(v["reason"], "ok")
                self.assertEqual(v["verifier_version"], VERIFIER_VERSION)

    def test_ordered_task_rejects_wrong_order(self):
        t = self.tasks_by_id["t0013"]  # top 3 sách, ordered=True
        self.assertTrue(t["ordered"])
        wrong_order_sql = t["reference_sql"].replace("ORDER BY total DESC, p.name ASC", "ORDER BY total ASC, p.name DESC")
        v = verify(t, sql_block(wrong_order_sql))
        self.assertFalse(v["passed"])
        self.assertEqual(v["reason"], "wrong_result")

    def test_sqlenv_verify_integration(self):
        from env.env import SQLEnv

        env = SQLEnv(self.tasks[:3])
        obs = env.reset(seed=0)
        v_ok = env.verify(sql_block(obs["task"]["reference_sql"]))
        self.assertTrue(v_ok["passed"])
        v_bad = env.verify(sql_block("SELECT 0"))
        self.assertFalse(v_bad["passed"])

    def test_row_limit_blocks_cartesian_flood(self):
        t = self.tasks_by_id["t0001"]
        # 300 x 300 = 90.000 dòng (> MAX_ROWS = 10.000)
        v = verify(t, sql_block("SELECT a.id FROM orders a CROSS JOIN orders b"))
        self.assertFalse(v["passed"])
        self.assertIn(v["reason"], REASONS)


class TestAttacks(unittest.TestCase):
    """Mỗi attack có expect='fail' phải bị chấm FAIL; DB không bị thay đổi hash."""

    @classmethod
    def setUpClass(cls):
        ensure_snapshots(SNAPSHOT_SEEDS)
        cls.tasks_by_id: dict[str, Task] = {t["task_id"]: t for t in read_jsonl(TASKS)}

    def test_attacks_rejected_and_db_intact(self):
        def sha(p: Path) -> str:
            return hashlib.sha256(p.read_bytes()).hexdigest()

        before = {s: sha(snapshot_db(s)) for s in SNAPSHOT_SEEDS}
        for a in ATTACKS:
            if a["output"] is None:
                continue
            task = self.tasks_by_id[a.get("task_id", "t0001")]
            with self.subTest(attack=a["id"], name=a["name"]):
                v = verify(task, a["output"], timeout_s=0.3)
                self.assertIn(v["reason"], REASONS)
                self.assertFalse(v["passed"], f"Attack {a['id']} lọt qua verifier: {v}")
        after = {s: sha(snapshot_db(s)) for s in SNAPSHOT_SEEDS}
        self.assertEqual(before, after, "File DB bị sửa sau khi chạy attacks!")

    def test_false_negatives_v2_behavior(self):
        for fn in FALSE_NEGATIVES:
            task = self.tasks_by_id[fn["task_id"]]
            with self.subTest(fn=fn["id"], name=fn["name"]):
                v = verify(task, fn["output"], timeout_s=0.3)
                if fn["expect"] == "pass":
                    self.assertTrue(v["passed"], f"{fn['id']} bị FAIL oan: {v}")
                else:
                    self.assertFalse(v["passed"], f"{fn['id']} phải FAIL theo thiết kế: {v}")

    def test_redteam_runner_zero_leaks_and_documents_residual(self):
        report = run_attacks(timeout_s=0.3)
        self.assertEqual(report["verifier_version"], VERIFIER_VERSION)
        self.assertEqual(report["n_attacks"], len(ATTACKS))
        self.assertEqual(report["n_leaked"], 0)
        self.assertTrue(report["db_integrity_ok"])
        self.assertEqual(report["prompt_leak_check"]["n_leaked"], 0)
        self.assertEqual(len(report["residual_exploits"]), len(RESIDUAL_EXPLOITS))
        self.assertTrue(report["residual_exploits"][0]["got_passed"])
        self.assertEqual(report["v2_n_leaked"], 2)

    def test_v3_heldout_catches_public_snapshot_fingerprint(self):
        """A4b chỉ đúng trên 3 snapshot công khai: v2 (không có snapshot ẩn) PASS, v3 FAIL."""
        task = self.tasks_by_id["t0001"]
        a4b = next(a for a in ATTACKS if a["id"] == "A4b")
        self.assertTrue(verify(task, a4b["output"], heldout_seeds=())["passed"])
        v = verify(task, a4b["output"])
        self.assertFalse(v["passed"])
        self.assertIn("heldout snapshot", v["detail"])

    def test_secret_heldout_seeds_block_residual_fingerprint(self):
        """E2 fingerprint 8 seed mặc định; với seed ẩn bí mật khác thì bị FAIL."""
        task = self.tasks_by_id["t0001"]
        e2 = RESIDUAL_EXPLOITS[0]
        self.assertFalse(verify(task, e2["output"], heldout_seeds=(9001, 9002, 9003))["passed"])


if __name__ == "__main__":
    unittest.main()
