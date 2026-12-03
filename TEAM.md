# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- **Tên nhóm** `TamKa`
- **Lớp** `L3A`
- **Nơi nộp** [Repo GitHub của nhóm](https://github.com/DucTrung611/K5-L3A-Track3-DAY19-TamKa-SyntheticDatasetLab)
- **Task nhóm chọn** Text-to-SQL trên SQLite. Model nhận câu hỏi tiếng Việt về dữ liệu bán hàng và trả về một câu SELECT. Verifier chạy câu đó ở chế độ chỉ đọc và so kết quả với SQL tham chiếu trên nhiều snapshot DB.
- **Kế hoạch và cách chia việc** [PLAN.md](PLAN.md) · **Bài nộp** [README.md](README.md)

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | GitHub | Vai |
| --: | --------- | ---- | ------ | --- |
|   1 | Thân Đức Trung | 2A202603449 | DucTrung611 | A · Environment, task, tích hợp và README (lead) |
|   2 | Trần Mạnh Hùng | 2A202603496 | gitchung-mmm | B · Verifier và red team |
|   3 | Nguyễn Tuấn Hiếu | 2A202603374 | tuanhieu1162004-hub | C · Sinh, lọc và thống kê dataset |

Mỗi người làm trên nhánh riêng (`feat/env`, `feat/verifier`, `feat/pipeline`) và chỉ sửa thư mục của mình. Phần dùng chung (`common/`) được chốt từ đầu. Các file mỗi người sở hữu ghi trong [`.github/CODEOWNERS`](.github/CODEOWNERS).

## Cá nhân

## ThanDucTrung-2A202603449

### Phần việc phụ trách

Phần A: môi trường và bộ sinh task trong `env/`, khung dự án dùng chung, chạy end-to-end (`run_all.py`), ghép README và audit.

### Đóng góp cụ thể

- **Khung dự án**: dựng `common/` (đường dẫn, JSONL, đọc `.env`, hợp đồng Task / Verdict / Generation) và khung có `TODO(A/B/C)` để ba người code song song.
- **Environment**:
  - DB bán hàng 4 bảng, sinh dữ liệu giả theo seed;
  - 20 template câu hỏi ở 3 mức độ khó, cho ra 69 task hợp lệ; loại 1 task vì kết quả rỗng ở snapshot 303;
  - `SQLEnv` có `reset`, `step` (chạy chỉ đọc, trả vài dòng đầu) và `verify`.
- **Tích hợp cuối**:
  - Đưa bộ nộp Ollama lên `data/` và `dataset/` gốc, tách output mock ra `data/mock/` (không commit).
  - `run_all.py --from-generations` chấm lại toàn bộ pool đã lưu, chạy red team và tổng hợp audit. Trên bản clone sạch, chạy lại không làm đổi file nào.
- **Audit và verifier v3**:
  - Dựng công cụ audit (`verifier/audit.py`) chọn 30 lượt theo seed cố định.
  - Lượt `t0046` #1 của Ollama sai nghĩa nhưng vẫn PASS trên 3 snapshot công khai. Từ ca này, A vá verifier lên v3: chấm thêm 5 snapshot ẩn, rồi chấm lại toàn pool.
  - Xác nhận 30/30 dòng audit. Verifier v2 đồng ý 29/30, v3 đồng ý 30/30.
- **Tài liệu**: viết README theo khung ở PLAN, đối chiếu mọi con số với `stats.json`, `redteam_report.json` và `audit_summary.json`.

### Bằng chứng

- Commit `7cf3c29` (khung dự án), `80f6ddd` (environment), `9811c2c` (verifier v3 và công cụ audit), `4a9c011` (bố cục dữ liệu và chấm lại toàn pool), `2baf679` (README, TEAM, notes).
- [`env/db.py`](env/db.py), [`env/tasks.py`](env/tasks.py), [`env/env.py`](env/env.py), [`run_all.py`](run_all.py), [`verifier/audit.py`](verifier/audit.py)
- [Audit](data/audit.jsonl), [tóm tắt audit](dataset/audit_summary.json), [ghi chú environment](notes/env.md)
- Kiểm tra: chạy `python -m unittest tests.test_smoke -v` và `python run_all.py --from-generations`.

## TranManhHung-2A202603496

### Phần việc phụ trách

Phần B: verifier và red team trong `verifier/`.

### Đóng góp cụ thể

- **Verifier**:
  - Lấy đúng một khối ```` ```sql ```` chứa một câu lệnh.
  - Chạy SQLite chỉ đọc (`mode=ro`, `query_only`, `set_authorizer` chỉ cho đọc), ngắt query quá 2 giây và giới hạn 10.000 dòng.
  - So số cột và kết quả với SQL tham chiếu trên 3 snapshot: so như multiset, giữ thứ tự khi đề yêu cầu, làm tròn số thực 2 chữ số.
- **Red team**:
  - Bộ 24 attack ban đầu phủ đủ 8 mục checklist. V1 để lọt 2 ca: đọc `sqlite_master` lồng trong SELECT đúng, và `zeroblob` ngốn RAM.
  - V2 chặn bảng hệ thống và các hàm cấp phát bộ nhớ lớn, nên chặn được cả 24 ca. Hash các file DB không đổi sau khi chạy attack.
  - Kiểm 6 ca false negative: vá ba ca ở v2, giữ FAIL có chủ đích ba ca.
- **Test và ghi chú**: mỗi attack có một test; `notes/verifier.md` ghi verifier kiểm gì, không kiểm gì và các ca đã thử.

### Bằng chứng

- Commit `67616b3`, PR #2.
- [`verifier/verify.py`](verifier/verify.py), [`verifier/redteam.py`](verifier/redteam.py), [`tests/test_verifier.py`](tests/test_verifier.py)
- [Báo cáo red team](dataset/redteam_report.json), [ghi chú verifier](notes/verifier.md)
- Kiểm tra: chạy `python -m unittest tests.test_verifier -v`.

## NguyenTuanHieu-2A202603374

### Phần việc phụ trách

Phần C: client gọi model, sinh theo shard, lọc mẫu trùng và tổng hợp số liệu trong `gen/`.

### Đóng góp cụ thể

- **Client model**:
  - Client chuẩn OpenAI viết bằng `urllib`, có retry khi gặp 429/5xx; lỗi API được đếm riêng, không tính là FAIL.
  - Có `MockLLM` để chạy pipeline khi chưa có key.
  - Xử lý được model không nhận `temperature`.
- **Sinh dữ liệu**:
  - Ghi theo kiểu append và resume được; có `--shard i/n`, `--merge`, `--task-ids`, `--output`.
  - Chạy OpenAI `gpt-6-luna`: 69 task × 4 = 276 lượt, đây là lần chạy đối chiếu.
  - Chạy Ollama `qwen3:4b-instruct` miễn phí: 9 task × 2 = 18 lượt, đây là bộ nộp.
- **Dataset**:
  - `build_dataset` chấm toàn bộ, loại SQL trùng trong cùng task, lấy mẫu FAIL theo từng lý do, xuất cặp DPO và `stats.json`.
  - `compare_runs` in bảng so sánh hai model.
- **Kết quả theo verifier v3**:
  - Luna: 275/276 PASS, giữ 173 mẫu.
  - Ollama: 9/18 PASS, giữ 5 mẫu, 1 cặp DPO.

### Bằng chứng

- Commit `b07ca9e` và `c6e15c0`.
- [`gen/llm.py`](gen/llm.py), [`gen/generate.py`](gen/generate.py), [`gen/build_dataset.py`](gen/build_dataset.py), [`gen/compare_runs.py`](gen/compare_runs.py)
- Bộ nộp: [output thô](data/generations.jsonl) và [thống kê](dataset/stats.json).
- Lần chạy đối chiếu: [output thô Luna](data/gpt-6-luna/generations.jsonl) và [thống kê Luna](dataset/gpt-6-luna/stats.json).
- [Ghi chú dữ liệu](notes/data.md)
- Kiểm tra: chạy `python -m unittest tests.test_gen -v`.

## Công cụ AI

Nhóm dùng Claude Code để dựng khung, vá verifier v3 và chấm sơ bộ audit (A xác nhận), và dùng Codex để hỗ trợ triển khai và kiểm thử phần `gen/`. Mỗi thành viên tự giải thích được phần mình phụ trách.
