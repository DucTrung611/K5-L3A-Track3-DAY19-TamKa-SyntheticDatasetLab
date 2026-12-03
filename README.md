# Text-to-SQL trên DB bán hàng: environment + verifier + dataset

Nhóm: DucTrung611 · gitchung-mmm · tuanhieu1162004-hub — LAB 19 (đề bài: [LAB.md](LAB.md), cách chấm: [RUBRIC.md](RUBRIC.md), kế hoạch: [PLAN.md](PLAN.md))

> **Trạng thái: đang làm.** Mọi `…` bên dưới sẽ được điền từ `dataset/stats.json` và `dataset/redteam_report.json`. Không điền số tay.

## Làm gì
…

## Verifier kiểm gì / không kiểm gì
- Kiểm: …
- Không kiểm: …

## Số liệu (từ `dataset/stats.json`, chạy ngày …)
Provider …, model …, temperature …, k = …, N task = … (đã loại … task không hợp lệ)
Sinh … lượt (… lỗi API, không tính vào pass rate) → PASS … (…%) → sau dedupe giữ …
Theo độ khó: easy …/…, medium …/…, hard …/…
Task có cả PASS và FAIL: …/… · toàn FAIL: … · toàn PASS: …
Lý do FAIL: …
Audit tay: đồng ý với verifier …/30, ca lệch: …

## Đã thử lừa verifier
…

## Còn thiếu / giới hạn
…

## Chạy lại
```bash
python -m unittest discover -s tests -v   # test
python run_all.py --mock                  # kiểm pipeline, không cần key
python run_all.py --from-generations      # chấm lại từ output đã lưu, không gọi API
cp .env.example .env                      # điền LLM_API_KEY, LLM_MODEL
python run_all.py --k 4                   # sinh lại (API không deterministic: số sẽ gần giống)
```

## Cấu trúc
| Thư mục | Nội dung |
|---|---|
| `common/` | đường dẫn, JSONL, `.env`, hợp đồng dữ liệu (dùng chung) |
| `env/` | DB SQLite theo seed, task generator, prompt, `SQLEnv` |
| `verifier/` | `verify()` + red team |
| `gen/` | client API chuẩn OpenAI, sinh dữ liệu, lọc, thống kê |
| `data/` | task, output thô của model, verdict |
| `dataset/` | `kept.jsonl`, `rejected_samples.jsonl`, `stats.json`, `redteam_report.json` |

Có dùng AI coding assistant (Claude Code) để dựng khung code; nhóm tự giải thích được verifier.
