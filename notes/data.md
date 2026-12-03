# Ghi chú sinh dữ liệu + số liệu · C (tuanhieu1162004-hub)

A ghép phần này vào README. Mọi con số copy từ `dataset/stats.json` (bộ nộp) và `dataset/gpt-6-luna/stats.json` (đối chiếu), chấm bằng verifier `v3`.

## Bố cục file
| Lần chạy | Output thô + verdict | Dataset + thống kê |
|---|---|---|
| **Bộ nộp** · Ollama `qwen3:4b-instruct` (miễn phí, chạy cục bộ) | `data/generations.jsonl`, `data/verdicts.jsonl` | `dataset/` (`kept`, `rejected_samples`, `pairs`, `stats`) |
| Đối chiếu · OpenAI `gpt-6-luna` (trả phí) | `data/gpt-6-luna/` | `dataset/gpt-6-luna/` |
| Kiểm pipeline · MockLLM | `data/mock/` (không commit) | `dataset/mock/` (không commit) |

`python run_all.py --from-generations` chấm lại bộ nộp và mọi thư mục `data/<tên>/` (trừ mock) mà không gọi API.

## Pilot
- Ollama `qwen3:4b-instruct` lần đầu trả HTTP 500 (tiến trình Ollama bị từ chối khi mở manifest model). Lần sinh đầy đủ 69 task × 4 khi đó chạy qua OpenAI `gpt-6-luna`.
- Luna gần như toàn PASS (*p* ≈ 1), nên hầu như không có task vừa PASS vừa FAIL. Bộ miễn phí Ollama chạy sau đó, trên 9 task (task đầu, giữa, cuối của mỗi mức độ khó) × k=2, và là bộ nộp.

## Bộ nộp: Ollama `qwen3:4b-instruct`
- Ngày 2026-12-03, temperature `0.8`, prompt `p1`, k=2, 9/69 task, cloud tắt.
- 18 lượt, 0 lỗi API, **9 PASS (50%)**, giữ **5** sau dedupe (loại 4 bản trùng). Cả 9 FAIL đều là `wrong_result`.
- Easy 5/6, medium 2/6, hard 2/6. 4 task toàn PASS, 4 task toàn FAIL, 1 task hỗn hợp → 1 cặp DPO trong `dataset/pairs.jsonl`.
- So với v2: PASS giảm từ 10 xuống 9, vì `t0046` #1 sai trên snapshot ẩn 606 (xem `notes/verifier.md`).
- Tổng 7.484 token, tổng độ trễ 273 s (khoảng 15 s/lượt).

## Đối chiếu: OpenAI `gpt-6-luna`
- API từ chối `temperature` và yêu cầu `max_completion_tokens`, nên client bỏ `temperature` và đặt ngân sách 1.024 token đầu ra. `temperature` trong thống kê là `null` (giá trị yêu cầu 0.8 ghi ở `requested_temperature`).
- 69 task × 4 = 276 lượt, 0 lỗi API, **275 PASS (99,64%)**, giữ 173 sau dedupe. Lượt FAIL duy nhất là `no_sql` (output rỗng). 68 task toàn PASS, 1 task hỗn hợp. Chấm lại bằng v3 không đổi số nào.
- Lượt FAIL duy nhất có output rỗng nên không tạo được cặp DPO.

## Nhận xét
- Pass rate = số PASS / số lượt có verdict (không tính lỗi API). `tasks_unjudged` đếm task có lượt sinh nhưng chưa có verdict.
- `k` = số thứ tự lượt lớn nhất + 1. `total_tokens` chỉ cộng các lượt có báo cáo token.
- Mỗi lý do FAIL có tối đa 3 mẫu trong `rejected_samples.jsonl`. Dedupe gộp các biến thể khác hoa thường hoặc khoảng trắng bên ngoài chuỗi được quote, trong cùng một task.
- Bộ nộp nhỏ (18 lượt, 6 lượt mỗi mức độ khó), nên pass rate theo độ khó dao động nhiều.

## Chạy lại
```text
python -X utf8 run_all.py --from-generations      # chấm lại toàn pool, không gọi API
python -X utf8 -m gen.compare_runs                 # bảng so sánh Ollama với Luna
```
Sinh lại bộ nộp cần Ollama cục bộ, xem mục "Chạy lại" trong README.
