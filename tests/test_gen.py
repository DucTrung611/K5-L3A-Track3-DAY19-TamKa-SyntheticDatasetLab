"""Test pipeline sinh + lọc. Owner: C · tuanhieu1162004-hub."""
import unittest

from gen.build_dataset import latest_generations, normalize_sql
from gen.generate import parse_shard, sample_seed


class TestHelpers(unittest.TestCase):
    def test_normalize_sql_for_dedupe(self):
        self.assertEqual(normalize_sql("SELECT  COUNT(*)\nFROM customers ;"), normalize_sql("select count(*) from customers"))

    def test_latest_generation_wins(self):
        rows = [
            {"task_id": "t0001", "sample_idx": 0, "output": None, "error": "HTTP 429"},
            {"task_id": "t0001", "sample_idx": 0, "output": "```sql\nSELECT 1\n```", "error": None},
        ]
        self.assertEqual(latest_generations(rows)[0]["error"], None)

    def test_shard_and_seed(self):
        self.assertEqual(parse_shard("2/3"), (2, 3))
        self.assertEqual(sample_seed("t0007", 2), 7002)

    @unittest.skip("TODO(C): MockLLM → generate → build_dataset trên 3 task viết tay")
    def test_mock_pipeline(self):
        pass


if __name__ == "__main__":
    unittest.main()
