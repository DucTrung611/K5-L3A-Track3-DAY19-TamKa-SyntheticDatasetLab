# Ghi chú environment + task · A (DucTrung611)

A ghép phần này vào README.

## Environment
- DB SQLite 4 bảng (`customers`, `products`, `orders`, `order_items`), dữ liệu giả sinh từ `random.Random(seed)`:
  50 khách, 30 sản phẩm, 300 đơn, khoảng 570–600 dòng order_items. Cùng seed → cùng dữ liệu (có test).
- 3 snapshot: seed 101, 202, 303. Phân bố city/category/status khác nhau giữa các snapshot,
  12 khách đầu và 12 sản phẩm đầu chia đều để city/category nào cũng có mặt.
- `unit_price` có thể thấp hơn `products.price` (giảm 5–20%): bẫy cho câu hỏi doanh thu và tiền giảm giá.
- `SQLEnv`: `reset(seed)` → task + prompt; `actions = ("submit_sql",)`; `step(sql)` chạy read-only trên
  snapshot đầu, trả 5 dòng đầu hoặc lỗi, có timeout, ghi trajectory; `verify()` gọi verifier của B.

## Task
- 20 template: 3 easy, 5 medium, 12 hard. Câu hỏi nói rõ cột trả về, thứ tự và cách phá hoà (tie-break).
- `python -m env.tasks` (mặc định `--per-template 5 --seed 19`): easy 2, medium 3, hard 4 task mỗi template
  → **69 task hợp lệ** (6 easy, 15 medium, 48 hard), **1 bị loại** (`empty_on_snapshot_303`). Xem `data/tasks_dropped.jsonl`.
- Task bị loại khi: reference lỗi, kết quả rỗng/NULL ở một snapshot, hoặc **giống nhau ở cả 3 snapshot**
  (khi đó trả hằng số sẽ PASS).
- Reference của template median và phần trăm đã đối chiếu với tính tay bằng Python trên cả 3 snapshot: khớp.

## Giới hạn
- Câu hỏi sinh theo template: ít đa dạng về cách hỏi, chỉ một schema.
- 3 snapshot công khai chỉ chặn hardcode; một SQL sai logic đã từng tình cờ đúng trên cả 3 snapshot (`t0046`, Ollama).
  Verifier v3 chấm thêm 5 snapshot ẩn (seed 404–808) do `make_db` sinh, không cần sửa environment.
