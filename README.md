# LAB 19 · Text-to-SQL trên dữ liệu bán hàng

Nhóm **TamKa · L3A**. [Thành viên](TEAM.md) · [Đề bài](LAB.md) · [Rubric](RUBRIC.md)

Model nhận câu hỏi tiếng Việt và schema SQLite, rồi viết một câu SQL. Các task gồm lọc đơn hàng, tính doanh thu, trung vị và xếp hạng sản phẩm. Pipeline lưu output thô, chấm từng lượt, giữ mẫu PASS sau khi loại trùng trong cùng task và lưu mẫu FAIL kèm lý do.

## Verifier và red team

Verifier v2 yêu cầu đúng một khối SQL chứa một câu lệnh, chạy SQLite chỉ đọc có timeout, rồi so số cột và kết quả với SQL tham chiếu trên ba snapshot. Phép so giữ bội số của các hàng, giữ thứ tự khi task yêu cầu và làm tròn số thực đến hai chữ số thập phân.

Bộ red team phủ 8 mục của lab. V1 để lọt 2/24 ca. V2 chặn cả 24 ca sau khi siết quyền đọc bảng hệ thống và các hàm có thể cấp phát nhiều bộ nhớ. Hash của ba snapshot giữ nguyên. Một ca kiểm tra bổ sung nhận diện các snapshot công khai vẫn PASS, nên khớp kết quả trên các snapshot này chưa đủ để chứng minh SQL đúng trên mọi dữ liệu. [Báo cáo red team](dataset/redteam_report.json) · [Ghi chú verifier](notes/verifier.md)

## Bộ nộp miễn phí bằng Ollama

Ngày 2026-12-03, nhóm chạy `qwen3:4b-instruct` cục bộ với cloud tắt, temperature `0.8`, prompt `p1` và verifier `v2`. Chọn 9 trong 69 task hợp lệ, lấy task đầu, giữa và cuối của mỗi mức độ khó. Hai lượt mỗi task cho **10/18 PASS (55,56%)**, 0 lỗi API và **6 mẫu giữ lại** sau khi loại 4 mẫu trùng. Cả 8 lượt FAIL đều là `wrong_result`. [Thống kê](dataset/ollama/stats.json) · [Mẫu giữ](dataset/ollama/kept.jsonl) · [Mẫu loại](dataset/ollama/rejected_samples.jsonl) · [Output thô](data/ollama/generations.jsonl) · [Verdict](data/ollama/verdicts.jsonl)

Easy 5/6, medium 2/6, hard 3/6. Có 4 task toàn PASS, 3 task toàn FAIL và 2 task có cả PASS lẫn FAIL. Phần tùy chọn xuất **2 cặp DPO** từ hai task hỗn hợp, mỗi cặp có cùng prompt, một output PASS và một output FAIL. [Cặp DPO](dataset/ollama/pairs.jsonl)

## Kết quả đối chiếu bằng OpenAI

Ngày 2026-12-03, OpenAI `gpt-6-luna`, prompt `p1`, API dùng temperature mặc định. Có **69 task hợp lệ**, loại 1 task. Mỗi task chạy 4 lượt, tổng **276 lượt**, 0 lỗi API. Verifier chấm **275 PASS (99,64%)** và 1 `no_sql` do output rỗng. Loại 102 mẫu trùng, giữ **173 mẫu**. [Thống kê](dataset/gpt-6-luna/stats.json) · [Mẫu giữ](dataset/gpt-6-luna/kept.jsonl) · [Mẫu loại](dataset/gpt-6-luna/rejected_samples.jsonl) · [Output thô](data/gpt-6-luna/generations.jsonl) · [Verdict](data/gpt-6-luna/verdicts.jsonl)

Easy 24/24, medium 60/60, hard 191/192. Có 68 task toàn PASS, 1 task có cả PASS lẫn FAIL và 0 task toàn FAIL. Dataset chỉ dùng một schema và các câu hỏi theo template. Tỷ lệ PASS cao khiến bộ task có ít trường hợp phân biệt các lượt sinh của Luna.

Nhóm xác nhận kết quả rà soát hỗ trợ bởi Codex trên 29 lượt lấy theo seed 19 và lượt FAIL duy nhất. Kết quả đồng thuận **30/30** với verifier. [Bản ghi rà soát](data/audit.jsonl)

## Chạy lại

```text
python -X utf8 -m unittest discover -s tests -v
python -X utf8 -m gen.compare_runs
python -X utf8 run_all.py --mock
python -X utf8 -m env.db
python -X utf8 -m gen.build_dataset --generations data/ollama/generations.jsonl --verdicts data/ollama/verdicts.jsonl --output-dir dataset/ollama --pairs
```

Các lệnh trên chạy offline, không cần key. Để chấm lại Luna, đổi `ollama` thành `gpt-6-luna` trong ba đường dẫn ở lệnh cuối và bỏ `--pairs`. Lần chạy Luna dùng OpenAI API. Bộ nộp miễn phí được sinh bằng Ollama cục bộ.

Để sinh lại bộ miễn phí trên PowerShell, chạy `$env:OLLAMA_NO_CLOUD = '1'; ollama serve` với model `qwen3:4b-instruct` đã cài. Trong cửa sổ khác, chạy:

```powershell
$env:LLM_PROVIDER = 'ollama'
$env:LLM_BASE_URL = 'http://127.0.0.1:11434/v1'
$env:LLM_API_KEY = 'ollama'
$env:LLM_MODEL = 'qwen3:4b-instruct'
python -X utf8 -m gen.generate --k 2 --task-ids t0001 t0004 t0006 t0007 t0014 t0021 t0022 t0046 t0069 --output data/ollama-rerun/generations.jsonl
```

Nhóm dùng Claude Code để dựng khung và Codex để hỗ trợ triển khai, kiểm thử và rà soát.
