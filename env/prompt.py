"""Prompt gửi cho model. Owner: A · DucTrung611.

Hợp đồng với B và C: model phải trả lời ĐÚNG MỘT khối ```sql ... ```.
Verifier của B chỉ đọc khối đó. Sửa câu chữ được, đổi quy ước định dạng thì báo cả nhóm
và ghi PROMPT_VERSION mới (C ghi version vào stats).
"""
from __future__ import annotations

from common.contracts import Task
from env.db import SCHEMA_SQL

PROMPT_VERSION = "p1"

PROMPT_TEMPLATE = """\
Bạn là chuyên gia SQLite. Cho schema sau:

{schema}
Câu hỏi: {question}

Viết MỘT câu lệnh SELECT duy nhất (SQLite) trả lời câu hỏi.
Chỉ trả lời bằng đúng một khối code dạng:
```sql
SELECT ...
```"""


def render_prompt(task: Task) -> str:
    """Prompt cho một task. Không bao giờ chèn reference_sql hay đáp án vào đây."""
    return PROMPT_TEMPLATE.format(schema=SCHEMA_SQL, question=task["question"])
