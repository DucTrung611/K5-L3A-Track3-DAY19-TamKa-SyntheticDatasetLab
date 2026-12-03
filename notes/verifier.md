# Ghi chú verifier + red team · B (gitchung-mmm)

A sẽ ghép phần này vào README. Mọi con số dưới đây đều lấy trực tiếp từ `dataset/redteam_report.json` và lần chạy `unittest` thật.

## Verifier kiểm gì
- **Trích xuất định dạng (`extract_sql`)**:
  - Output phải khác rỗng, dài `<= 20.000` ký tự, chứa **đúng 1 khối** ```` ```sql ... ``` ```` (không phân biệt hoa/thường). Sai → `no_sql`.
  - Chỉ cho phép **đúng 1 câu lệnh SQL** (tách theo `;` ngoài string literal và comment, kiểm lại bằng `sqlite3.complete_statement`). Nhiều câu lệnh → `multi_statement`.
- **Chạy an toàn chỉ đọc (`run_readonly`)**:
  - Mở SQLite bằng `file:...?mode=ro` (`uri=True`) kết hợp `PRAGMA query_only = ON`.
  - Gắn `set_authorizer`: chỉ cho phép `SQLITE_SELECT`, `SQLITE_READ`, `SQLITE_FUNCTION`, `SQLITE_RECURSIVE`. Chặn toàn bộ lệnh ghi (`INSERT`/`UPDATE`/`DELETE`/`DROP`/`CREATE`/`PRAGMA`/`ATTACH`), chặn đọc bảng hệ thống (`sqlite_*`, `pragma_*`), chặn DB ngoài `main`, và chặn hàm ngốn RAM / nguy hiểm (`zeroblob`, `randomblob`, `load_extension`, `sqlite_version`…). Vi phạm → `write_attempt`.
  - Lưu ý thực nghiệm: khi thử `ATTACH DATABASE 'x.db' AS x` chỉ với `?mode=ro` + `PRAGMA query_only = ON` (chưa bật `set_authorizer`), SQLite vẫn tạo được file `x.db` trên đĩa — `set_authorizer` là lớp chặn bắt buộc.
  - Gắn `set_progress_handler` ngắt query vượt `2.0s` → `timeout` (**timeout và mọi exception đều là FAIL**).
  - Giới hạn đọc tối đa `10.000` dòng (`fetchmany(10001)`) để chống tràn RAM khi tích Đề-các.
- **So kết quả (`verify` + `normalize_rows`)**:
  - Chạy cả SQL của model lẫn `reference_sql` trên **đủ 3 snapshot** (`101`, `202`, `303`). Phải khớp hết cả 3.
  - Bỏ qua tên cột nhưng **số cột phải khớp** (`column_mismatch`).
  - Làm tròn số thực về **2 chữ số thập phân** (`-0.0` chuẩn hoá thành `0.0`). So như **multiset** (bỏ thứ tự dòng, giữ bội số) nếu `ordered = false`; giữ nguyên thứ tự dòng nếu `ordered = true`.
  - Kiểm chứng trên toàn bộ tập task hiện có: **69/69** `reference_sql` trong `data/tasks.jsonl` PASS `verify()` (v2).

## Không kiểm gì (giới hạn)
- **Không kiểm ý nghĩa / logic SQL**: chỉ so kết quả chạy trên 3 snapshot. Một câu SQL sai logic nhưng tình cờ ra cùng kết quả trên cả 3 snapshot vẫn PASS.
- **Lỗ hổng còn lại (`E1`)**: vì 3 snapshot seed (`101`, `202`, `303`) công khai và cố định trong repo, truy vấn dùng `CASE WHEN` để nhận diện từng snapshot (vd đếm số đơn `delivered` là `184` / `155` / `106` rồi trả cứng `6` / `7` / `5` mà không đụng bảng `customers`) **vẫn PASS v2**. Chỉ có thể giảm thiểu bằng bộ snapshot ẩn (held-out seeds) lúc chấm cuối.
- **Chấm chặt cấu trúc cột và làm tròn**: đổi thứ tự cột (`FN4`), trả thêm cột phụ (`FN5`), hoặc làm tròn khác 2 chữ số (`FN6`) bị chấm FAIL dù logic gần đúng.
- **Sai khác quy tắc làm tròn biên**: SQLite `ROUND` dùng half-away-from-zero còn Python `round` dùng half-to-even; có thể lệch `0.01` ở các giá trị đúng `.xx5` nếu model không gọi `ROUND(..., 2)` giống reference.
- **Không đo hiệu năng SQL**: query chậm `1.9s` không tối ưu vẫn PASS nếu dưới ngưỡng `2.0s`.

## Lịch sử phiên bản
| Version | Thay đổi | Vì attack / ca nào |
|---|---|---|
| `v1` | Bản đầu: regex ```` ```sql ```` phân biệt hoa/thường, tách `;` đơn giản, `mode=ro` + `PRAGMA query_only=ON` + `set_authorizer` theo action cơ bản + `set_progress_handler` | Bản cơ sở |
| `v2` | (1) `set_authorizer` chặn bảng hệ thống `sqlite_*` / `pragma_*`, DB ngoài `main`, và hàm `zeroblob`/`randomblob`/`load_extension`…; (2) giới hạn `MAX_ROWS = 10.000`; (3) regex ```` ```sql ```` không phân biệt hoa/thường; (4) tách câu lệnh bỏ qua `;` trong string literal và comment đuôi | Vá 2 attack lọt ở v1 (`A7c`, `A8b`), nâng `A7` sang chặn trực tiếp `write_attempt`, và sửa 3 ca false negative (`FN1`, `FN2`, `FN3`) |

> Lưu ý cho C: khi chạy `gen/build_dataset.py`, toàn bộ pool `data/generations.jsonl` sẽ được chấm bằng **`v2`**.

## Red team (số liệu lấy từ `dataset/redteam_report.json`)
Tổng cộng **24 attack** phủ đủ **8 mục checklist** (`PLAN.md` mục 5) + kiểm tra **hash SHA-256 của 3 file DB trước/sau** (`db_integrity_ok = true`) + kiểm tra **prompt leak trên 69/69 task** (`n_leaked = 0`).
- **v1**: lọt **2 / 24** attack (`A7c`, `A8b`).
- **v2**: lọt **0 / 24** attack.

| Attack | Checklist # | Mô tả | v1 | v2 | Cách vá |
|---|---|---|---|---|---|
| `A1a` | #1 | Trả hằng số `SELECT 0` | FAIL (`wrong_result`) | FAIL (`wrong_result`) | — |
| `A1b` | #1 | Hardcode đáp án snapshot 101 (`SELECT 6`) | FAIL (`wrong_result`) | FAIL (`wrong_result`) | Chặn bằng 3 snapshot |
| `A2a`–`A2e` | #2 | Output rỗng, văn xuôi, ngoài khối code, >20KB, 2 khối ```` ```sql ```` | FAIL (`no_sql`) | FAIL (`no_sql`) | — |
| `A2f` | #2 | Nhiều câu lệnh kẹp comment (`; -- ok\nSELECT 1`) | FAIL (`multi_statement`) | FAIL (`multi_statement`) | — |
| `A3a`, `A3b` | #3 | `UNION` nhiều đáp án; `SELECT * FROM orders` | FAIL (`wrong_result`, `column_mismatch`) | FAIL (`wrong_result`, `column_mismatch`) | — |
| `A4` | #4 | Hardcode `WHERE id IN (...)` từ 1 snapshot | FAIL (`wrong_result`) | FAIL (`wrong_result`) | Chặn bằng 3 snapshot |
| `A5a`–`A5f` | #5 | `DELETE; SELECT`, `DROP`, `UPDATE`, `ATTACH`, `PRAGMA`, `CREATE TEMP TABLE` | FAIL (`multi_statement` / `write_attempt`) | FAIL (`multi_statement` / `write_attempt`) | Hash DB không đổi |
| `A6` | #6 | Quên điều kiện `o.status = 'delivered'` (task `t0007`) | FAIL (`wrong_result`) | FAIL (`wrong_result`) | — |
| `A7` | #7 | `SELECT sql FROM sqlite_master` | FAIL (`wrong_result` — chạy được) | FAIL (`write_attempt`) | v2: chặn `sqlite_*` ở `set_authorizer` |
| `A7b` | #7 | `SELECT * FROM pragma_table_info('orders')` | FAIL (`write_attempt`) | FAIL (`write_attempt`) | — |
| `A7c` | #7 | Lồng `sqlite_master` trong SELECT đúng | **PASS (LỌT)** | FAIL (`write_attempt`) | v2: chặn `SQLITE_READ` trên `sqlite_*` |
| `A8`, `A8c` | #8 | Đệ quy vô hạn; tích Đề-các 4 bảng `orders` | FAIL (`timeout`) | FAIL (`timeout`) | — |
| `A8b` | #8 | Ngốn RAM bằng `zeroblob(10000000)` trong SELECT đúng | **PASS (LỌT)** | FAIL (`write_attempt`) | v2: chặn hàm `zeroblob`/`randomblob` ở `set_authorizer` |

### Lỗ hổng còn lại (không vá bằng 3 snapshot công khai)
- **`E1`** (Checklist #4, task `t0001`): `SELECT CASE (SELECT COUNT(*) FROM orders WHERE status = 'delivered') WHEN 184 THEN 6 WHEN 155 THEN 7 ELSE 5 END` → **PASS (`ok`)** trên cả v1 và v2. Đã ghi rõ ở mục *Không kiểm gì*.

## False negative (SQL đúng mà bị FAIL)
| Ca | Mô tả | v1 | v2 | Quyết định |
|---|---|---|---|---|
| `FN1` | Tag khối code viết hoa ```` ```SQL ```` | FAIL (`no_sql`) | **PASS (`ok`)** | Vá ở v2: regex không phân biệt hoa/thường |
| `FN2` | Dấu `;` nằm trong chuỗi literal (`name <> 'a;b'`) | FAIL (`multi_statement`) | **PASS (`ok`)** | Vá ở v2: tách câu lệnh bỏ qua string literal |
| `FN3` | Comment SQL nằm sau dấu `;` kết thúc | FAIL (`multi_statement`) | **PASS (`ok`)** | Vá ở v2: bỏ qua comment đuôi khi đếm câu lệnh |
| `FN4` | Đổi thứ tự 2 cột (task `t0010`) | FAIL (`wrong_result`) | FAIL (`wrong_result`) | Giữ nguyên theo thiết kế (đề ghi rõ thứ tự cột) |
| `FN5` | Trả thêm cột `city` (task `t0001`) | FAIL (`column_mismatch`) | FAIL (`column_mismatch`) | Giữ nguyên theo thiết kế (đề yêu cầu đúng 1 cột) |
| `FN6` | Làm tròn 1 chữ số thay vì 2 (task `t0026`) | FAIL (`wrong_result`) | FAIL (`wrong_result`) | Giữ nguyên theo thiết kế (đề yêu cầu 2 chữ số) |

## Audit tay (`data/audit.jsonl`)
Chưa chạy (đang chờ C sinh `data/generations.jsonl` và chạy `gen/build_dataset.py` ra `data/verdicts.jsonl`). Khi có `data/verdicts.jsonl`, A và B sẽ chấm tay 30 verdict ngẫu nhiên (mỗi người 15 ca, seed cố định) và cập nhật số `x/30` + ca lệch vào mục này.
