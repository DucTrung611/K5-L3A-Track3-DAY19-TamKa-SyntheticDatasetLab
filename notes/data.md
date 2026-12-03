# Ghi chú sinh dữ liệu + số liệu · C (tuanhieu1162004-hub)

A sẽ ghép phần này vào README. Mọi con số copy từ dataset/stats.json.

## Pilot
A và B đã merge vào `main`. Trong lần thử cục bộ, Ollama với `qwen3:4b-instruct` trả HTTP 500 vì tiến trình Ollama bị từ chối khi mở manifest model. Lần sinh chính sau đó chạy thành công qua OpenAI.

## Kết quả chạy MockLLM

Ngày 2026-12-03, chạy cả ba shard với `k=4`, temperature `0.8`, prompt `p1`, rồi ghép và chấm lại bằng verifier `v2`. Từ `dataset/stats.json`:

- 69 task hợp lệ, 1 task bị loại. 276 lượt sinh, 0 lỗi API, 154 PASS (55,8%), giữ 67 sau dedupe.
- Easy 10/24, medium 35/60, hard 109/192. Có 60 task hỗn hợp, 7 task toàn PASS và 2 task toàn FAIL.
- FAIL gồm 56 `wrong_result`, 34 `column_mismatch` và 32 `no_sql`.

MockLLM dùng SQL tham chiếu để tạo một phần output. Các số trên mô tả lần chạy kiểm tra pipeline.

## Lần chạy chính
- A, B, C lần lượt dùng `--shard 1/3`, `--shard 2/3`, `--shard 3/3` với cùng danh sách task, provider, model, temperature và k. C chạy `python -m gen.generate --k 4 --shard 3/3`.
- Khi có đủ ba file, C chạy `python -m gen.generate --merge 3`, rồi `python -m gen.build_dataset`. Bước chấm lại chỉ cần output đã lưu, task, snapshot và verifier.
- Khi đổi cấu hình hoặc chuyển từ mock sang API, lưu file generations cũ sang tên khác trước khi chạy. Khi tiếp tục với cùng cấu hình, pipeline bỏ qua lượt đã có output thành công và thử lại lượt lỗi.

## Lần chạy gpt-6-luna

- Cấu hình hiện tại dùng OpenAI `gpt-6-luna`. API từ chối `temperature` và yêu cầu `max_completion_tokens`, nên client bỏ `temperature` và đặt ngân sách 1.024 token đầu ra. `temperature` trong thống kê là `null`.
- Theo `dataset/gpt-6-luna/stats.json`, ngày 2026-12-03 có 275/276 lượt PASS (99,64%), 0 lỗi API và 173 mẫu sau dedupe. Ca FAIL duy nhất có lý do `no_sql`. Trong 69 task, 68 task toàn PASS và 1 task có cả PASS lẫn FAIL.
- Output thô và verdict nằm ở `data/gpt-6-luna/`. Dataset và thống kê nằm ở `dataset/gpt-6-luna/`. Codex đọc và đối chiếu 30 lượt trong `data/audit.jsonl`, đồng thuận 30/30. Nhóm đã xác nhận kết quả rà soát.

## Nhận xét
- Pass rate lấy số PASS chia số lượt có verdict từ verifier. Nếu chưa có lượt được chấm, tỷ lệ là `null`. Các nhóm task toàn PASS, toàn FAIL và hỗn hợp được tính trên những lượt đã chấm. `tasks_unjudged` đếm task đã có lượt sinh nhưng chưa có verdict từ verifier.
- `k` là số thứ tự lượt lớn nhất cộng một trong file generations sau khi bỏ bản ghi cũ. `total_tokens` chỉ cộng các lượt có báo cáo token. `total_latency_s` cộng độ trễ của các lượt còn lại sau resume, kể cả retry bên trong từng request.
- Mỗi lý do FAIL có tối đa ba mẫu để đọc lại. Lỗi API có trong verdict và thống kê. Dedupe gộp các biến thể khác hoa thường hoặc khoảng trắng bên ngoài phần SQL được quote trong cùng một task.

## Bộ nộp miễn phí và cặp DPO

Ollama `qwen3:4b-instruct` chạy cục bộ với cloud tắt. Theo `dataset/ollama/stats.json`, lần chạy có 9 task × 2 lượt, 10/18 PASS, 6 mẫu giữ sau dedupe và 2 cặp DPO. Output thô và verdict nằm trong `data/ollama/`. `--pairs` lấy một output PASS và một output FAIL có nội dung trên cùng prompt cho mỗi task hỗn hợp.
