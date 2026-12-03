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
