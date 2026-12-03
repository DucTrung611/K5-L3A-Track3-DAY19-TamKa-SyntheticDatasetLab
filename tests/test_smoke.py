"""Test khung: mọi module import được, hợp đồng chung không bị phá. Owner: A · DucTrung611.

Chạy:  python -m unittest discover -s tests -v
Chạy trước mỗi lần merge vào main.
"""
import importlib
import tempfile
import unittest
from pathlib import Path

from common.contracts import REASONS, SNAPSHOT_SEEDS, Generation, Task, Verdict, missing_keys
from common.jsonl import append_jsonl, read_jsonl, write_jsonl

MODULES = [
    "common.paths", "common.jsonl", "common.config", "common.contracts",
    "env.db", "env.tasks", "env.prompt", "env.env",
    "verifier.verify", "verifier.redteam",
    "gen.llm", "gen.generate", "gen.build_dataset",
]


class TestSkeleton(unittest.TestCase):
    def test_all_modules_import(self):
        for name in MODULES:
            with self.subTest(module=name):
                importlib.import_module(name)

    def test_contract_constants(self):
        self.assertEqual(REASONS[0], "ok")
        self.assertGreaterEqual(len(SNAPSHOT_SEEDS), 2)

    def test_jsonl_roundtrip_vietnamese(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.jsonl"
            write_jsonl(p, [{"q": "Đà Nẵng"}])
            append_jsonl(p, {"q": "Huế"})
            self.assertEqual(read_jsonl(p), [{"q": "Đà Nẵng"}, {"q": "Huế"}])

    def test_prompt_has_sql_block_rule_and_no_reference(self):
        from env.prompt import render_prompt
        task = {"task_id": "t0001", "question": "Có bao nhiêu khách ở Huế?", "reference_sql": "SELECT 'BI_MAT'"}
        prompt = render_prompt(task)
        self.assertIn("```sql", prompt)
        self.assertIn("Có bao nhiêu khách ở Huế?", prompt)
        self.assertNotIn("BI_MAT", prompt)

    def test_shard_split_covers_all_tasks_once(self):
        from gen.generate import select_shard
        tasks = [{"task_id": f"t{i:04d}"} for i in range(1, 11)]
        parts = [select_shard(tasks, (i, 3)) for i in (1, 2, 3)]
        ids = sorted(t["task_id"] for part in parts for t in part)
        self.assertEqual(ids, [t["task_id"] for t in tasks])


class TestEnvironment(unittest.TestCase):
    """Environment của A: DB deterministic, task hợp lệ, step chỉ đọc."""

    def test_make_db_deterministic_and_only_schema_tables(self):
        import hashlib
        import sqlite3

        from env.db import make_db

        def digest(p):
            con = sqlite3.connect(p)
            try:
                tables = sorted(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'"))
                return tables, hashlib.sha256("\n".join(con.iterdump()).encode()).hexdigest()
            finally:
                con.close()

        with tempfile.TemporaryDirectory() as d:
            a, b, c = (make_db(s, Path(d) / f"{n}.db") for n, s in (("a", 101), ("b", 101), ("c", 202)))
            self.assertEqual(digest(a), digest(b))
            self.assertNotEqual(digest(a)[1], digest(c)[1])
            self.assertEqual(digest(a)[0], ["customers", "order_items", "orders", "products"])

    def test_generated_tasks_are_valid(self):
        from env.tasks import TEMPLATES, generate_tasks, validate_task
        tasks, _ = generate_tasks(n_per_template=1, seed=7)
        self.assertEqual({t["template"] for t in tasks}, {tpl.name for tpl in TEMPLATES})
        for t in tasks:
            with self.subTest(task=t["template"]):
                self.assertEqual(missing_keys(t, Task), [])
                self.assertEqual(validate_task(t), (True, "ok"))
                self.assertNotIn(t["reference_sql"], t["question"])

    def test_validate_rejects_constant_and_empty(self):
        from env.tasks import validate_task
        base: Task = {"task_id": "x", "template": "x", "difficulty": "easy", "question": "?", "reference_sql": "",
                      "ordered": False, "snapshot_seeds": list(SNAPSHOT_SEEDS)}
        self.assertEqual(validate_task({**base, "reference_sql": "SELECT COUNT(*) FROM products"})[1],
                         "same_on_all_snapshots")
        self.assertTrue(validate_task({**base, "reference_sql": "SELECT name FROM products WHERE 0"})[1]
                        .startswith("empty_on_snapshot"))
        self.assertTrue(validate_task({**base, "reference_sql": "SELECT nope FROM products"})[1]
                        .startswith("reference_error"))

    def test_env_step_is_readonly_and_times_out(self):
        from env.env import SQLEnv
        from env.tasks import generate_tasks
        env = SQLEnv(generate_tasks(n_per_template=1, seed=7)[0])
        env.reset(seed=0)
        self.assertTrue(env.step("SELECT COUNT(*) FROM customers")["ok"])
        self.assertFalse(env.step("DELETE FROM orders")["ok"])
        self.assertFalse(env.step("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) "
                                  "SELECT COUNT(*) FROM c", timeout_s=0.3)["ok"])
        self.assertEqual(env.step("SELECT COUNT(*) FROM orders")["rows"][0][0], 300)  # DELETE không có tác dụng
        self.assertEqual(len(env.history), 4)


class TestDataFilesFollowContract(unittest.TestCase):
    """Khi đã có file thật thì kiểm luôn field. Chưa có thì bỏ qua."""

    def check_file(self, path, contract):
        rows = read_jsonl(path)
        if not rows:
            self.skipTest(f"chưa có {path.name}")
        for i, row in enumerate(rows):
            self.assertEqual(missing_keys(row, contract), [], f"{path.name} dòng {i + 1}")

    def test_tasks(self):
        from common.paths import TASKS
        self.check_file(TASKS, Task)

    def test_generations(self):
        from common.paths import GENERATIONS
        self.check_file(GENERATIONS, Generation)
        for row in read_jsonl(GENERATIONS):
            self.assertNotIn("api_key", row)

    def test_verdicts(self):
        from common.paths import VERDICTS
        rows = [r for r in read_jsonl(VERDICTS) if r.get("reason") != "api_error"]
        if not rows:
            self.skipTest("chưa có verdicts.jsonl")
        for r in rows:
            self.assertEqual(missing_keys(r, Verdict), [])
            self.assertIn(r["reason"], REASONS)


if __name__ == "__main__":
    unittest.main()
