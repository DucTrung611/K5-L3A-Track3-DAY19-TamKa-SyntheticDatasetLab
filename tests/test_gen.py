"""Test pipeline sinh + lọc. Owner: C · tuanhieu1162004-hub."""
import unittest
import json
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from common.config import LLMConfig
from common.jsonl import append_jsonl, read_jsonl
from gen.build_dataset import compute_stats, latest_generations, normalize_sql, select_kept, select_pairs, select_rejected, verify_all
from gen.generate import generate, parse_shard, sample_seed
from gen.llm import LLMClient


class TestHelpers(unittest.TestCase):
    def test_normalize_sql_for_dedupe(self):
        self.assertEqual(normalize_sql("SELECT  COUNT(*)\nFROM customers ;"), normalize_sql("select count(*) from customers"))
        self.assertNotEqual(normalize_sql("SELECT 'A  B'"), normalize_sql("SELECT 'a b'"))

    def test_latest_generation_wins(self):
        rows = [
            {"task_id": "t0001", "sample_idx": 0, "output": None, "error": "HTTP 429"},
            {"task_id": "t0001", "sample_idx": 0, "output": "```sql\nSELECT 1\n```", "error": None},
        ]
        self.assertEqual(latest_generations(rows)[0]["error"], None)

    def test_shard_and_seed(self):
        self.assertEqual(parse_shard("2/3"), (2, 3))
        self.assertEqual(sample_seed("t0007", 2), 7002)

    def test_mock_pipeline(self):
        tasks = [
            {"task_id": f"t{i:04d}", "template": "test", "difficulty": difficulty,
             "question": f"Trả số {i}", "reference_sql": f"SELECT {i}",
             "ordered": False, "snapshot_seeds": [101]}
            for i, difficulty in enumerate(("easy", "medium", "hard"), 1)
        ]
        task_map = {task["task_id"]: task for task in tasks}

        def judge(task, output):
            sql = output.splitlines()[1] if output.startswith("```sql\n") else None
            passed = sql == task["reference_sql"]
            reason = "ok" if passed else "wrong_result" if sql else "no_sql"
            return {"passed": passed, "reason": reason, "sql": sql, "detail": "", "verifier_version": "test"}

        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            path = Path(folder) / "generations.jsonl"
            options = dict(k=4, temperature=0.8, sleep_s=0, mock=True, out_path=path)
            generate(tasks, **options)
            rows = read_jsonl(path)
            append_jsonl(path, {**rows[0], "output": None, "error": "HTTP 429"})
            generate(tasks, **options)
            self.assertEqual(len(read_jsonl(path)), 14)
            gens = latest_generations(read_jsonl(path))
            self.assertEqual(gens, rows)

        gens[0] = {**gens[0], "output": None, "error": "HTTP 429"}
        with patch("gen.build_dataset.verify", side_effect=judge) as verify:
            verdicts = verify_all(task_map, gens)
        self.assertEqual(verify.call_count, 11)
        kept = select_kept(task_map, verdicts)
        rejected = select_rejected(verdicts, gens)
        stats = compute_stats(task_map, gens, verdicts, kept)
        self.assertEqual(stats["n_api_error"], 1)
        self.assertEqual(stats["pass_rate"], stats["n_pass"] / 11)
        self.assertGreater(stats["n_dedup_removed"], 0)
        self.assertTrue(rejected)
        self.assertNotIn("api_error", {row["reason"] for row in rejected})

    def test_pairs_skip_empty_output_and_api_errors(self):
        tasks = {"t0001": {"question": "Trả số 1"}}
        outputs = ["SELECT 1", "  ", "Lỗi API", "SELECT 2"]
        gens = [{"task_id": "t0001", "sample_idx": i, "output": output} for i, output in enumerate(outputs)]
        verdicts = [
            {"task_id": "t0001", "sample_idx": i, "passed": i == 0, "reason": reason}
            for i, reason in enumerate(("ok", "no_sql", "api_error", "wrong_result"))
        ]
        pair, = select_pairs(tasks, gens, verdicts)
        self.assertIn("Trả số 1", pair["prompt"])
        self.assertEqual(pair["chosen"], "SELECT 1")
        self.assertEqual(pair["rejected"], "SELECT 2")

    def test_api_retries_429(self):
        client = LLMClient(LLMConfig("test", "https://example.test/v1", "secret", "test-model"))
        error = HTTPError("https://example.test", 429, "secret", {"Retry-After": "1"}, None)
        response = BytesIO(b'{"choices":[{"message":{"content":"done"}}],"usage":{"total_tokens":5}}')
        with patch("gen.llm.urllib.request.urlopen", side_effect=[error, response]) as request:
            with patch("gen.llm.time.sleep") as sleep:
                result = client.complete("prompt", temperature=0.8, seed=42)
        sleep.assert_called_once_with(1)
        self.assertEqual(request.call_count, 2)
        self.assertEqual(result.text, "done")
        self.assertEqual(result.usage, {"total_tokens": 5})

    def test_gpt_6_luna_request_omits_temperature(self):
        client = LLMClient(LLMConfig("openai", "https://example.test/v1", "secret", "gpt-6-luna"))
        response = BytesIO(b'{"choices":[{"message":{"content":"done"}}]}')
        with patch("gen.llm.urllib.request.urlopen", return_value=response) as request:
            result = client.complete("prompt", temperature=0.8, seed=42)
        body = json.loads(request.call_args.args[0].data)
        self.assertEqual(result.text, "done")
        self.assertIn("max_completion_tokens", body)
        self.assertNotIn("max_tokens", body)
        self.assertNotIn("temperature", body)


if __name__ == "__main__":
    unittest.main()
