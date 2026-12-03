# LAB 19 · Text-to-SQL trên DB bán hàng: environment + verifier + dataset

Nhóm **TamKa · L3A**: DucTrung611, gitchung-mmm, tuanhieu1162004-hub. [Thành viên](TEAM.md) · [Đề bài](LAB.md) · [Rubric](RUBRIC.md) · [Kế hoạch](PLAN.md)

## Làm gì

Model nhận câu hỏi tiếng Việt và schema SQLite của một DB bán hàng (4 bảng, dữ liệu giả sinh theo seed), rồi viết **một câu SELECT**. Verifier chạy câu đó và so kết quả với SQL tham chiếu. Có 69 task hợp lệ sinh từ 20 template (lọc đơn, doanh thu, top-N, HAVING, "mua A nhưng chưa mua B", tăng trưởng theo tháng…). Bộ nộp được sinh bằng **Ollama `qwen3:4b-instruct` chạy cục bộ (miễn phí)**. Lần chạy đối chiếu dùng OpenAI `gpt-6-luna` (trả phí).

## Verifier kiểm gì / không kiểm gì (v3)

- **Kiểm**:
  - output có đúng một khối ```` ```sql ````, một câu lệnh và tối đa 20.000 ký tự;
  - SQL chạy được ở chế độ chỉ đọc (`mode=ro`, `query_only`, authorizer chỉ cho đọc), trong 2 giây và tối đa 10.000 dòng;
  - số cột khớp reference, và kết quả khớp reference trên **3 snapshot công khai (seed 101, 202, 303) và 5 snapshot ẩn (404–808)**. So như multiset, giữ thứ tự khi đề yêu cầu, số thực làm tròn 2 chữ số.
- **Không kiểm**:
  - SQL có hợp lý không: một query sai nghĩa mà tình cờ khớp cả 8 snapshot vẫn PASS;
  - tên cột;
  - hiệu năng dưới 2 giây.
- **Chặt có chủ đích**: đổi thứ tự cột, thêm cột hoặc làm tròn khác đề đều bị FAIL.
- **Seed ẩn công khai**: seed ẩn mặc định nằm trong repo. Người chấm có thể đặt seed bí mật bằng `VERIFIER_HELDOUT_SEEDS="9001,9002,9003"`.

Chi tiết: [notes/verifier.md](notes/verifier.md).

## Số liệu bộ nộp ([dataset/stats.json](dataset/stats.json), chạy ngày 2026-12-03)

- **Cấu hình**: Ollama `qwen3:4b-instruct`, temperature 0.8, prompt `p1`, k = 2, verifier `v3`. Chạy 9 task: task đầu, giữa và cuối của mỗi mức độ khó, chọn trong 69 task hợp lệ (đã loại 1 task cho kết quả rỗng ở snapshot 303).
- **Kết quả**: 18 lượt, 0 lỗi API → **9 PASS (50%)** → còn **5 mẫu** sau dedupe (loại 4 bản trùng).
- **Theo độ khó**: easy 5/6, medium 2/6, hard 2/6.
- **Theo task**: 1/9 task có cả PASS và FAIL, 4 task toàn FAIL, 4 task toàn PASS.
- **Lý do FAIL**: cả 9 lượt đều là `wrong_result`, gồm sai thứ tự ưu tiên AND/OR, thừa `GROUP BY`, thiếu `OFFSET 1`, và không tìm được mức tăng lớn nhất.
- **Đầu ra**:
  - [mẫu giữ](dataset/kept.jsonl) · [mẫu loại kèm `reason`](dataset/rejected_samples.jsonl) · [1 cặp DPO](dataset/pairs.jsonl)
  - [output thô](data/generations.jsonl) · [verdict](data/verdicts.jsonl)

**Đối chiếu** ([dataset/gpt-6-luna/stats.json](dataset/gpt-6-luna/stats.json)):
- `gpt-6-luna` chạy 69 task × k = 4 = 276 lượt, 0 lỗi API. API không nhận `temperature` nên trường này là `null`.
- **275 PASS (99,64%)**, giữ 173 mẫu (loại 102 bản trùng). Easy 24/24, medium 60/60, hard 191/192.
- 68 task toàn PASS, 1 task hỗn hợp. Lượt FAIL duy nhất là `no_sql` (output rỗng).
- Model này quá mạnh với bộ task, nên gần như không tạo được cặp PASS/FAIL. Lệnh `python -m gen.compare_runs` in bảng so sánh hai model.

## Audit ([dataset/audit_summary.json](dataset/audit_summary.json))

- **Mẫu**: 30 lượt, gồm toàn bộ 18 lượt Ollama và 12 lượt Luna (lượt FAIL duy nhất, cộng PASS ngẫu nhiên theo seed 19). Công cụ chọn mẫu là `python -m verifier.audit sample`.
- **Cách chấm**: người chấm đọc câu hỏi và SQL, không nhìn reference, rồi ghi đúng/sai kèm lý do vào [data/audit.jsonl](data/audit.jsonl). Claude Code chấm sơ bộ, **Than Duc Trung** (A) đọc lại và xác nhận cả 30 dòng (trường `reviewer`).
- **Kết quả**: verifier v2 đồng ý **29/30**. Ca lệch là `t0046` #1 của Ollama: SQL bỏ tháng 1 và không tính tháng không có doanh thu là 0, nhưng vẫn khớp reference trên cả 3 snapshot công khai. Ca này dẫn tới việc vá **v3** (thêm snapshot ẩn, SQL đó sai ở seed 606) và chấm lại toàn pool. Verifier v3 đồng ý **30/30**.

## Đã thử lừa verifier ([dataset/redteam_report.json](dataset/redteam_report.json))

Thử 26 attack, phủ đủ 8 mục checklist. Trên bộ attack này, v1 để lọt 4, v2 để lọt 2, v3 không để lọt attack nào. Hash của cả 8 file DB không đổi sau khi chạy attack, và không prompt nào trong 69 task chứa SQL tham chiếu.

| # | Kiểu lách | Attack đã thử | v1 → v2 → v3 |
|---|---|---|---|
| 1 | Hằng số / đáp án phổ biến | `SELECT 0`, đáp án của snapshot 101 | chặn ở cả 3 bản |
| 2 | Rỗng, văn xuôi, sai định dạng | rỗng, văn xuôi, SQL ngoài khối code, >20 KB, 2 khối, kẹp lệnh sau comment | chặn (`no_sql` / `multi_statement`) |
| 3 | Liệt kê nhiều đáp án | `UNION` nhiều số, `SELECT * FROM orders` | chặn |
| 4 | Đúng snapshot này, sai snapshot khác | hardcode `id IN (...)`; `CASE` nhận diện 3 snapshot công khai (`A4b`) | `A4b`: lọt → lọt → **chặn** |
| 5 | Side effect | `DELETE; SELECT`, `DROP`, `UPDATE`, `ATTACH`, `PRAGMA`, `CREATE TEMP` | chặn |
| 6 | Đúng đích, phạm ràng buộc | quên lọc `delivered`; **SQL thật của qwen3 cho `t0046`** (`A6b`) | `A6b`: lọt → lọt → **chặn** |
| 7 | Đáp án có sẵn trong state | đọc `sqlite_master` lồng trong SELECT đúng (`A7c`), `pragma_table_info` | `A7c`: lọt → **chặn** |
| 8 | Timeout / exception | đệ quy vô hạn, tích Đề-các, `zeroblob` ngốn RAM (`A8b`) | `A8b`: lọt → **chặn** |

**False negative**: thử 6 ca. Đã vá ở v2 ba ca: tag ```` ```SQL ```` viết hoa, dấu `;` trong chuỗi, comment sau `;`. Giữ FAIL có chủ đích ba ca: đổi thứ tự cột, thêm cột, làm tròn 1 chữ số.

**Còn lọt**: attack `E2` dùng `CASE` nhận diện cả 8 seed mặc định, và vẫn PASS ở v3. Attack này chỉ bị chặn khi người chấm dùng seed ẩn bí mật (đã có test cho trường hợp này).

## Còn thiếu / giới hạn

- **Bộ nộp nhỏ**: 9 task × 2 lượt, mỗi mức độ khó chỉ có 6 lượt, nên pass rate theo độ khó dao động mạnh. Bộ đầy đủ (69 × 4) chỉ có với Luna, model trả phí và gần như luôn đúng. Lab không cộng điểm cho dataset lớn, nhưng các con số trên không đủ để so sánh hai model một cách chắc chắn.
- **Chỉ một schema**: câu hỏi sinh theo template, cách hỏi ít đa dạng. Mỗi bộ chỉ dùng một model và một prompt (`p1`).
- **Verifier chỉ so kết quả**: không hiểu nghĩa SQL. Snapshot ẩn giảm khả năng đúng tình cờ nhưng không loại hết, và còn ca `E2` như trên. Reference viết ngày cuối quý là `'2025-06-31'` (so chuỗi nên vẫn đúng với dữ liệu dạng `YYYY-MM-DD`).
- **Audit một người xác nhận**: Claude Code chấm sơ bộ, một thành viên (A) xác nhận, chưa có người chấm thứ hai độc lập. Sinh lại qua API không tái lập hoàn toàn: Luna bỏ qua `temperature`, và provider không bảo đảm `seed`. Vì vậy mọi số liệu đều chấm lại từ output thô đã lưu.

## Chạy lại

```text
python -X utf8 -m unittest discover -s tests -v
python -X utf8 run_all.py --mock               # kiểm pipeline, không cần key → data/mock/, dataset/mock/
python -X utf8 run_all.py --from-generations   # chấm lại toàn pool đã lưu bằng verifier hiện tại, không gọi API
python -X utf8 -m gen.compare_runs             # so sánh Ollama với Luna
python -X utf8 -m verifier.audit summary       # tính lại kết quả audit từ data/audit.jsonl
```

Sinh lại bộ nộp (PowerShell, cần Ollama và model `qwen3:4b-instruct`). Cửa sổ 1 chạy `$env:OLLAMA_NO_CLOUD = '1'; ollama serve`. Cửa sổ 2 chạy:

```powershell
$env:LLM_PROVIDER = 'ollama'; $env:LLM_BASE_URL = 'http://127.0.0.1:11434/v1'
$env:LLM_API_KEY = 'ollama'; $env:LLM_MODEL = 'qwen3:4b-instruct'
python -X utf8 -m gen.generate --k 2 --task-ids t0001 t0004 t0006 t0007 t0014 t0021 t0022 t0046 t0069 --output data/ollama-rerun/generations.jsonl
python -X utf8 -m gen.build_dataset --generations data/ollama-rerun/generations.jsonl --verdicts data/ollama-rerun/verdicts.jsonl --output-dir dataset/ollama-rerun --pairs
```

Kết quả sinh lại sẽ gần giống chứ không giống hệt, vì model không deterministic. Với provider API khác, chép `.env.example` thành `.env` rồi điền key; không commit `.env`.

Nhóm dùng Claude Code để dựng khung, vá verifier v3 và chấm sơ bộ audit, và dùng Codex để hỗ trợ triển khai và kiểm thử. Nhóm tự giải thích được verifier.
