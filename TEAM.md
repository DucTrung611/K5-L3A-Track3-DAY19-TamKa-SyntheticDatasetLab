# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- **Tên nhóm** `TamKa`
- **Lớp** `L3A`
- **Nơi nộp** [Repo GitHub của nhóm](https://github.com/DucTrung611/K5-L3A-Track3-DAY19-TamKa-SyntheticDatasetLab)
- **Task nhóm chọn** Text-to-SQL trên SQLite. Model nhận câu hỏi tiếng Việt về dữ liệu bán hàng và trả về một câu truy vấn SQL.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Thân Đức Trung | 2A202603449 | A · Environment và task |
|   2 | Trần Mạnh Hùng | 2A202603496 | B · Verifier và red team |
|   3 | Nguyễn Tuấn Hiếu | 2A202603374 | C · Sinh, lọc và thống kê dataset |

## Cá nhân

## ThanDucTrung-2A202603449

### Phần việc phụ trách

Phần A, phụ trách môi trường và bộ sinh task trong `env/`.

### Đóng góp cụ thể

Dựng dữ liệu bán hàng giả lập theo seed, tạo câu hỏi tiếng Việt kèm SQL tham chiếu và lọc task không đạt điều kiện. `SQLEnv` cung cấp `reset`, `step` và `verify`.

### Bằng chứng

Commit `80f6ddd`, [`env/db.py`](env/db.py), [`env/tasks.py`](env/tasks.py) và [`env/env.py`](env/env.py). Chạy `python -m unittest tests.test_smoke -v` để kiểm tra môi trường.

## TranManhHung-2A202603496

### Phần việc phụ trách

Phần B, phụ trách verifier và red team trong `verifier/`.

### Đóng góp cụ thể

Verifier chạy SQL ở chế độ chỉ đọc và so kết quả với SQL tham chiếu trên ba snapshot. Bộ red team ghi nhận hai ca lọt ở v1. V2 bổ sung chặn truy vấn bảng hệ thống và các hàm có thể cấp phát bộ nhớ lớn. Cả 24 ca trong bộ kiểm thử được chặn ở v2.

### Bằng chứng

Commit `67616b3`, [`verifier/verify.py`](verifier/verify.py) và [báo cáo red team](dataset/redteam_report.json). Chạy `python -m unittest tests.test_verifier -v` để kiểm tra verifier.

## NguyenTuanHieu-2A202603374

### Phần việc phụ trách

Phần C, phụ trách client gọi model, sinh theo shard, lọc mẫu trùng và tổng hợp số liệu trong `gen/`.

### Đóng góp cụ thể

Lần chạy `gpt-6-luna` sinh 276 lượt trên 69 task. Verifier v2 chấm 275 lượt PASS, loại một lượt vì `no_sql` và gộp 102 mẫu trùng, còn 173 mẫu. Codex hỗ trợ triển khai, kiểm thử và rà soát 30 lượt. Nhóm đã xác nhận kết quả rà soát.

### Bằng chứng

[Output thô](data/gpt-6-luna/generations.jsonl), [verdict](data/gpt-6-luna/verdicts.jsonl) và [thống kê](dataset/gpt-6-luna/stats.json). Chạy `python -m unittest tests.test_gen -v` để kiểm tra pipeline.
