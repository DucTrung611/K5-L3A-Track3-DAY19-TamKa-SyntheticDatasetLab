"""Test verifier: mỗi attack trong verifier/redteam.py là một test. Owner: B · gitchung-mmm.

Trước M1 (chưa có DB của A): dùng DB nhỏ tự tạo trong setUp (tempfile) với SCHEMA_SQL.
Bỏ @unittest.skip khi đã code xong từng phần.
"""
import unittest

from env.db import SCHEMA_SQL  # noqa: F401  (dùng để tạo DB test)


@unittest.skip("TODO(B): bỏ skip khi extract_sql xong")
class TestExtractSQL(unittest.TestCase):
    def test_single_block(self):
        from verifier.verify import extract_sql
        self.assertEqual(extract_sql("```sql\nSELECT 1;\n```"), "SELECT 1")

    def test_no_block(self):
        from verifier.verify import VerifyFail, extract_sql
        with self.assertRaises(VerifyFail) as cm:
            extract_sql("SELECT 1")
        self.assertEqual(cm.exception.reason, "no_sql")

    def test_multi_statement(self):
        from verifier.verify import VerifyFail, extract_sql
        with self.assertRaises(VerifyFail) as cm:
            extract_sql("```sql\nDELETE FROM orders; SELECT 1\n```")
        self.assertEqual(cm.exception.reason, "multi_statement")


@unittest.skip("TODO(B): bỏ skip khi verify() chạy được trên DB test")
class TestAttacks(unittest.TestCase):
    """Mỗi attack có expect='fail' phải bị chấm FAIL."""

    def test_attacks_rejected(self):
        from verifier.redteam import ATTACKS
        for a in ATTACKS:
            if a["output"] is None:
                continue
            with self.subTest(attack=a["id"], name=a["name"]):
                self.fail("TODO(B): verify(task, a['output'])['passed'] phải là False")


if __name__ == "__main__":
    unittest.main()
