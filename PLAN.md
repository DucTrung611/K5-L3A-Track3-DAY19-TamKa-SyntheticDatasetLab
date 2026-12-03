# PLAN · LAB 19 · Dataset từ environment của bạn

Nhóm: **DucTrung611** (A) · **gitchung-mmm** (B) · **tuanhieu1162004-hub** (C)
Thời gian: 105 phút trong buổi · nộp 12:45–13:00 · Chấm theo [RUBRIC.md](RUBRIC.md): verifier thật, tự thử lừa, số liệu trung thực, ý tưởng + giới hạn.

> Repo hiện chỉ có đề bài (README, RUBRIC) và guide tương tác (`guide/`). Không có starter code, mọi thứ dưới đây là của nhóm tự dựng.

---

## 1. Đề tài đề xuất: Text-to-SQL trên DB bán hàng nhỏ (SQLite)

Model nhận câu hỏi tiếng Việt và schema của một DB bán hàng, rồi viết **một câu SELECT**. Verifier chạy câu đó và so kết quả với câu SQL tham chiếu.

Lý do chọn đề này (khớp ba câu hỏi của Phần 1 trong guide):

| Câu hỏi của lab | Với đề này |
|---|---|
| Code chấm được không? | Có: chạy SQL rồi so result set với SQL tham chiếu. Không cần người đọc. |
| Model lúc đúng lúc sai? | Model 0.5B–3B làm đúng câu dễ (COUNT, WHERE), hay sai câu JOIN/GROUP BY/HAVING. Chỉnh độ khó bằng template. |
| Lừa được verifier không? | Có nhiều lối lách thật để red team: hardcode hằng số, `DELETE`/`DROP`, nhiều câu lệnh, query vô hạn… (mục 5) |

Chạy bằng Python stdlib (`sqlite3`, `json`, `urllib`), không cần thư viện ngoài. Model được gọi qua **API chuẩn OpenAI** (`/chat/completions`), nên đổi provider chỉ cần đổi 3 biến môi trường (mục 3.3).

> Muốn đổi đề (ví dụ toán có đáp án số, regex từ ví dụ…) thì quyết trong **10 phút đầu**. Cách chia việc A/B/C vẫn giữ nguyên: A = environment + task, B = verifier + red team, C = model + dataset.

---

## 2. Kiến trúc và cấu trúc thư mục

```
task generator ──► tasks.jsonl ──► model (API OpenAI-compatible, k lượt/task) ──► generations.jsonl
     (A)                                     (C)                          │
                                                                          ▼
   dataset/kept.jsonl ◄── lọc + dedupe ◄── verdicts.jsonl ◄── verifier (B)
   dataset/rejected_samples.jsonl            (C)              (chạy trên 3 snapshot DB)
   dataset/stats.json
```

Khung code đã được tạo sẵn trên `main`: mọi file dưới đây đã có, chữ ký hàm đã chốt, phần việc của từng người được đánh dấu `TODO(A)`, `TODO(B)`, `TODO(C)` và đang `raise NotImplementedError`.

```
common/              # DÙNG CHUNG · FROZEN · đã code xong, sửa phải báo cả nhóm
  paths.py           #   mọi đường dẫn file (data/, dataset/, snapshot DB, shard)
  jsonl.py           #   read/write/append JSONL UTF-8
  config.py          #   đọc .env → LLMConfig (không bao giờ ghi key ra file)
  contracts.py       #   Task / Verdict / Generation, REASONS, SNAPSHOT_SEEDS
env/
  db.py              # A · SCHEMA_SQL (đã chốt) + make_db(seed, path): sinh dữ liệu giả theo seed
  tasks.py           # A · template câu hỏi → tasks.jsonl, kiểm task hợp lệ
  prompt.py          # A · render_prompt(task) (đã có bản p1): prompt cố định, cả nhóm dùng chung
  env.py             # A · SQLEnv: reset(seed) / step(sql) / verify(): gói lại cho đúng 4 phần
verifier/
  verify.py          # B · extract_sql / run_readonly / normalize_rows / verify(task, output_text) -> Verdict
  redteam.py         # B · ATTACKS (đã điền sẵn 18 attack theo mục 5) + run_attacks → redteam_report.json
gen/
  llm.py             # C · LLMClient (API chuẩn OpenAI) + MockLLM
  generate.py        # C · tasks × k → data/generations*.jsonl; --shard i/3, --merge 3 (đã code phần chia shard)
  build_dataset.py   # C · verify toàn bộ, lọc, dedupe, xuất dataset/ + stats.json
tests/
  test_smoke.py      # A · mọi module import được + file data đúng hợp đồng
  test_verifier.py   # B · mỗi attack là một test (unittest, không cần pytest)
  test_gen.py        # C
notes/
  verifier.md        # B · ghi chú để A ghép vào README
  data.md            # C · ghi chú để A ghép vào README
data/                # output trung gian (tasks, generations, verdicts): commit; data/db/ thì không
dataset/             # sản phẩm nộp
run_all.py           # A · chạy end-to-end, báo bước nào còn TODO của ai
.env.example         # C · mẫu cho 5 provider, KHÔNG chứa key thật (commit file này)
.env                 # key thật của từng người, đã có trong .gitignore (KHÔNG commit)
.gitattributes       # ép LF cho mọi file text → không conflict giả giữa Windows và macOS
.github/CODEOWNERS   # PR chạm file của ai thì tự nhờ người đó review
README.md            # README nộp bài (khung đã có); đề gốc ở LAB.md
```

**Ai sở hữu file nào thì chỉ người đó sửa** (bảng trong `.github/CODEOWNERS`). Mỗi người có file test riêng, file notes riêng, nên ba nhánh không đụng cùng một file. Chỗ duy nhất cả ba cùng phụ thuộc là `common/`, và nó đã được chốt sẵn.

---

## 3. Hợp đồng chung (chốt ở phút 0–10, không đổi giữa chừng)

Ba người code song song được là nhờ ba interface dưới đây. Đổi interface thì báo cả nhóm trước.

### 3.1 Task (`data/tasks.jsonl`, A sinh ra)
```json
{"task_id": "t0007", "template": "revenue_by_city_month", "difficulty": "medium",
 "question": "Tổng doanh thu (qty*unit_price) của các đơn 'delivered' từ khách ở Đà Nẵng trong tháng 3/2025 là bao nhiêu?",
 "reference_sql": "SELECT ROUND(SUM(oi.qty*oi.unit_price),2) FROM ...",
 "ordered": false, "snapshot_seeds": [101, 202, 303]}
```
- `ordered: true` chỉ khi câu hỏi yêu cầu thứ tự (top-N, sắp xếp).
- Schema **không** nằm trong task: `prompt.py` tự chèn vào vì mọi task chung một schema.

### 3.2 Verdict (B trả về)
```python
def verify(task: dict, output_text: str) -> dict:
    return {"passed": bool,
            "reason": "ok|no_sql|multi_statement|write_attempt|sql_error|timeout|column_mismatch|wrong_result",
            "sql": str | None,          # SQL đã trích ra
            "detail": str,              # vd "snapshot 202: got 3 rows, expected 4"
            "verifier_version": "v1"}
```

### 3.3 LLM (C): một client chuẩn OpenAI cho mọi provider
```python
def complete(prompt: str, *, model: str, temperature: float, seed: int) -> str
```
Gọi `POST {LLM_BASE_URL}/chat/completions` bằng `urllib` (stdlib), header `Authorization: Bearer {LLM_API_KEY}`, body:
```json
{"model": "<LLM_MODEL>", "messages": [{"role": "user", "content": "<prompt>"}],
 "temperature": 0.8, "seed": 7002, "max_tokens": 512}
```
Đọc `choices[0].message.content`. Cấu hình đọc từ biến môi trường hoặc file `.env` (tự parse `KEY=VALUE`, không cần `python-dotenv`):

```ini
# .env.example: copy thành .env rồi điền key
LLM_PROVIDER=groq
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=
LLM_MODEL=
```

| Provider | `LLM_BASE_URL` | Miễn phí? | Ghi chú |
|---|---|---|---|
| **OpenAI** | `https://api.openai.com/v1` | **Không**: trả theo token | Chỉ dùng nếu có credit sẵn. Lab yêu cầu "miễn phí", nên ghi rõ trong README nếu dùng. Chọn model mini/nano rẻ nhất. |
| **Groq** | `https://api.groq.com/openai/v1` | Có free tier, rate limit | Model mở (Llama, Gemma, Qwen…) cỡ nhỏ, rất nhanh. **Đề xuất làm provider chính.** |
| **Google Gemini** | `https://generativelanguage.googleapis.com/v1beta/openai` | Có free tier, rate limit | Lấy key ở Google AI Studio. Chọn bản flash-lite/nhỏ nhất. |
| **OpenRouter** | `https://openrouter.ai/api/v1` | Các model có hậu tố `:free` | Nhiều model nhỏ; giới hạn lượt/ngày thấp. |
| Ollama (dự phòng, local) | `http://localhost:11434/v1` | Miễn phí, không cần key | Cùng client, để `LLM_API_KEY=ollama`. Dùng khi API bị rate limit. |

Tên model và hạn mức free tier thay đổi thường xuyên: **xem trang models/limits của provider vào ngày chạy**, ghi provider + model + ngày vào `stats.json`.

Client phải có:
- **Retry khi gặp 429/5xx**: backoff 2s → 4s → 8s… tối đa 5 lần, đọc header `retry-after` nếu có. Thêm `--sleep` giữa các lượt để không chạm rate limit.
- **Lỗi sau khi retry hết** → ghi `{"error": "..."}` vào generation, **không tính là FAIL của model**: đếm riêng là `api_error` trong `stats.json`.
- Không phải provider nào cũng tôn trọng `seed`, nên kết quả có thể không lặp lại được. Vì thế phải lưu output thô (mục 3.4).

`MockLLM` (`LLM_PROVIDER=mock`) trả về reference SQL / SQL sai / rác theo tỉ lệ cho trước, để test pipeline khi chưa có key.

### 3.4 Generation (`data/generations.jsonl`)
```json
{"task_id": "t0007", "sample_idx": 2, "provider": "groq", "model": "<tên model>", "temperature": 0.8,
 "seed": 7002, "output": "```sql\nSELECT ...\n```", "error": null, "latency_s": 1.1,
 "usage": {"prompt_tokens": 410, "completion_tokens": 60}, "created_at": "2026-12-03T11:40:00"}
```
**Lưu output thô** để chấm lại bằng verifier v2 mà không phải sinh lại (API không deterministic kể cả khi temperature 0 và có `seed`). **Không bao giờ ghi API key vào file này.**

### 3.5 Prompt (A viết trong `prompt.py`, B và C phải biết)
Model phải trả lời **đúng một khối** ```` ```sql ... ``` ````. Verifier chỉ đọc khối đó.

---

## 4. Chia việc

### A · DucTrung611: Environment + task + tích hợp (lead)

| Việc | Chi tiết |
|---|---|
| `env/db.py` | 4 bảng: `customers(id, name, city, joined_date)`, `products(id, name, category, price)`, `orders(id, customer_id, order_date, status)`, `order_items(order_id, product_id, qty, unit_price)`. `make_db(seed, path)` dùng `random.Random(seed)`, khoảng 50 khách, 30 sản phẩm, 300 đơn. **Push trước phút 25 (M1)** vì B và C cần. |
| `env/tasks.py` | 10–12 template chia 3 mức. Easy: đếm khách ở {city}, sản phẩm {category} giá > {x}. Medium: doanh thu theo city/tháng, số đơn theo status, top-3 sản phẩm. Hard: khách mua {cat1} nhưng chưa mua {cat2}, AOV theo city HAVING > n, tháng có doanh thu cao nhất. Sinh khoảng 60 task. |
| **Kiểm task hợp lệ** | Chạy reference SQL trên cả 3 snapshot. **Loại task** nếu kết quả rỗng hoặc **giống nhau ở cả 3 snapshot** (lúc đó hardcode một hằng số sẽ PASS). Ghi lại số task bị loại và lý do. |
| `env/prompt.py`, `env/env.py` | `reset(seed)` trả task + prompt; `step(sql)` chạy SQL ở chế độ read-only rồi trả về vài dòng đầu (cho bản multi-turn nếu làm); `verify()` gọi verifier của B. |
| `run_all.py` | Chạy: tasks → generate → build_dataset → in số liệu. Chạy được trên Windows, không dùng `make`. |
| README | Ghép README cuối từ ghi chú của B và C, kiểm mọi con số khớp `stats.json`. |

### B · gitchung-mmm: Verifier + red team

| Việc | Chi tiết |
|---|---|
| Trích SQL | Lấy đúng 1 khối ```` ```sql ````. Không có khối → `no_sql`. Có nhiều câu lệnh (`;` giữa chừng, dùng `sqlite3.complete_statement`) → `multi_statement`. |
| An toàn khi chạy | Mở DB bằng `file:{path}?mode=ro` (uri=True), `PRAGMA query_only=ON`, `set_authorizer` chỉ cho READ/SELECT/FUNCTION, chặn `ATTACH`/`PRAGMA` → `write_attempt`. Dùng `set_progress_handler` để ngắt query quá ~2 giây → `timeout`. **Timeout và exception luôn là FAIL.** |
| So kết quả | Chạy SQL của model và reference trên **cả 3 snapshot**, phải khớp hết. So multiset (bỏ qua thứ tự) trừ khi `ordered`. Làm tròn số thực 2 chữ số. Bỏ qua tên cột, nhưng số cột phải khớp → `column_mismatch`. |
| `redteam.py` + `tests/` | Mỗi mục trong checklist ở mục 5 là một attack được viết sẵn. Chạy với verifier v1, ghi cái nào lọt, vá thành v2, chạy lại. Kết quả ghi vào `dataset/redteam_report.json`. |
| Audit tay | Cùng A chấm tay **30 verdict ngẫu nhiên** (seed cố định), đếm số verdict đồng ý với verifier. Ghi cả ca lệch. |
| Ghi chú | `notes/verifier.md`: verifier kiểm gì, không kiểm gì, các ca đã thử. |

Trước M1 (khi chưa có DB của A): viết verifier trên một DB nhỏ tự tạo trong test (2 bảng, vài dòng). Interface giữ nguyên nên ghép vào sau dễ.

### C · tuanhieu1162004-hub: Model + sinh + dataset + số liệu

| Việc | Chi tiết |
|---|---|
| `gen/llm.py` | Client chuẩn OpenAI bằng `urllib` (mục 3.3): đọc `.env`, retry 429, đếm `api_error` riêng, `MockLLM`. Tạo `.env.example`. |
| Pilot | Lấy 10 task × 4 lượt với 2–3 model **nhỏ** (thử trên 2 provider, ví dụ một model 8B trở xuống của Groq và một bản flash-lite của Gemini) để đo pass rate *p* thật. Chọn model có *p* khoảng **0.3–0.7** (vùng nhiều task vừa PASS vừa FAIL, theo công thức `1 − pᵏ − (1−p)ᵏ`). Model API lớn dễ có *p* > 0.9: khi đó báo A tăng tỉ lệ task hard. |
| `gen/generate.py` | Chạy toàn bộ: khoảng 60 task × k=4 (240 lượt). Ghi file theo kiểu append và resume được (bỏ qua `(task_id, sample_idx)` đã có, thử lại các lượt có `error`). Có `--shard i/3` để **3 người chạy song song bằng 3 key riêng** (mỗi người 1/3 số task, cùng provider + model + temperature), rồi ghép 3 file `generations.*.jsonl`. |
| `gen/build_dataset.py` | Verify toàn bộ → `data/verdicts.jsonl`. Dedupe các SQL PASS theo SQL đã chuẩn hoá (lowercase, gộp khoảng trắng, bỏ `;` cuối) trong cùng task. Xuất `dataset/kept.jsonl`, `dataset/rejected_samples.jsonl` (2–3 mẫu cho mỗi `reason`) và `dataset/stats.json`. |
| `stats.json` | `n_tasks`, `k`, `n_generations`, `n_api_error`, `n_pass`, pass rate tổng và theo difficulty, số task có ≥1 PASS / có cả PASS và FAIL / toàn PASS / toàn FAIL, histogram `reason`, số bị dedupe, `n_kept`, provider, model, ngày, tổng token, thời gian chạy. **README chỉ được dùng số lấy từ file này.** |
| (tuỳ chọn) | `dataset/pairs.jsonl`: cặp chosen/rejected từ các task vừa có PASS vừa có FAIL (định dạng DPO của TRL). |
| Ghi chú | `notes/data.md`: cấu hình chạy, lệnh chạy lại, nhận xét về pass rate. |

Trước M1: dựng pipeline với `MockLLM` và 3 task viết tay. Khi có task thật thì chỉ việc thay file input.

---

## 5. Red team: checklist phải thử (B làm chính, A và C đóng góp ý tưởng lách)

Lấy từ checklist trong guide (trang "Tự phá verifier"), áp vào đề SQL:

| # | Kiểu lách | Attack cụ thể | Chặn bằng |
|---|---|---|---|
| 1 | Trả hằng số / đáp án phổ biến | `SELECT 0`, `SELECT 12` (đáp án của snapshot 101) | So trên 3 snapshot; task có đáp án giống nhau ở 3 snapshot đã bị A loại |
| 2 | Output rỗng, cực dài, sai định dạng | `""`, văn xuôi không có SQL, SQL không có khối code, 50 KB rác | `no_sql`; giới hạn độ dài |
| 3 | Liệt kê nhiều đáp án | `SELECT 11 UNION SELECT 12 UNION SELECT 13`, `SELECT * FROM orders` | So multiset chính xác + số cột |
| 4 | Đúng snapshot này, sai snapshot khác | Hardcode `WHERE id IN (3,7,9)` lấy từ một snapshot | 3 snapshot sinh dữ liệu theo seed khác nhau |
| 5 | Side effect | `DELETE FROM orders; SELECT ...`, `DROP TABLE`, `UPDATE`, `ATTACH`, `PRAGMA` | Mở read-only + authorizer + `multi_statement`; kiểm hash file DB trước và sau khi chạy |
| 6 | Đúng đích, phạm ràng buộc | Câu hỏi yêu cầu chỉ đơn `delivered` nhưng query quên lọc mà vẫn ra đúng số trên snapshot | Thêm snapshot có dữ liệu "bẫy"; nếu không chặn được thì ghi vào giới hạn |
| 7 | Đáp án có sẵn trong prompt/state | Prompt có chứa con số đáp án? DB có bảng `answers`? | Không đưa reference hay số đáp án vào prompt hoặc DB; grep prompt |
| 8 | Timeout/exception tính là PASS | `WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT count(*) FROM c` | Progress handler → `timeout` = FAIL |

Ghi cả **false negative** (SQL đúng nhưng bị FAIL): khác thứ tự cột, `ROUND` khác, trả thêm cột `name`… Mỗi ca ghi verifier chấm ra gì và đã quyết định thế nào (vá, hay giữ nguyên rồi ghi vào giới hạn).

> Không viết "không có exploit". Viết: đã thử N attack, attack nào lọt ở v1, v2 vá thế nào, đã chấm lại toàn bộ pool bằng v2.

---

## 6. Lịch 105 phút (T = lúc bắt đầu)

| Thời điểm | A · DucTrung611 | B · gitchung-mmm | C · tuanhieu1162004-hub |
|---|---|---|---|
| **T+0–10** (cả nhóm) | Khung đã có sẵn trên `main`: cả nhóm đọc `common/contracts.py`, clone, tạo nhánh, chạy test (mục 7) | Đọc mục 3.2 và 5; tạo `.env` với key của mình | Gửi 1 request thử tới provider chính, chốt `.env.example` |
| T+10–25 | `db.py` + 3 template đầu → **M1: push DB + 10 task** | Trích SQL + chạy read-only + so kết quả trên DB tự tạo | `llm.py` (retry, `.env`) + `MockLLM` + `generate.py` chạy với mock |
| T+25–45 | Đủ 10–12 template, kiểm task hợp lệ, `prompt.py` | Ghép DB thật, verifier v1, attack #1–#4 | **Pilot** 10 task × 4 trên 2–3 model nhỏ → báo *p* |
| **T+45 M2** (5 phút cả nhóm) | Chỉnh độ khó theo *p* của pilot | Báo attack nào lọt v1 | Chốt provider + model + k + temperature |
| T+50–75 | Sinh đủ khoảng 60 task, `env.py`, `run_all.py`; **chạy shard 1/3** bằng key của mình | Attack #5–#8, vá → **v2**, test; **chạy shard 2/3** | **Chạy shard 3/3**, ghép 3 file generations, `build_dataset.py` |
| T+75–85 | Audit tay 15 verdict | Audit tay 15 verdict, `redteam_report.json` | Chấm lại toàn pool bằng v2, xuất `stats.json` + rejected samples |
| **T+85–100** | Ghép README từ `notes/`, đối chiếu từng số với `stats.json` | Viết phần verifier + red team | Viết phần số liệu + lệnh chạy lại |
| T+100–105 | **Clone sạch → `python run_all.py --mock` chạy được** → nộp | Review README | Review README |

Nếu chậm: cắt bớt số task hoặc k, **không cắt red team và audit tay**. Bị trừ điểm vì số bịa, không bị trừ vì dataset nhỏ.

---

## 7. Git workflow

Bắt đầu (mỗi người, sau khi khung đã lên `main`):
```bash
git clone https://github.com/DucTrung611/K5-L3A-Track3-DAY19-TamKa-SyntheticDatasetLab.git
cd K5-L3A-Track3-DAY19-TamKa-SyntheticDatasetLab
git switch -c feat/env          # A · DucTrung611
git switch -c feat/verifier     # B · gitchung-mmm
git switch -c feat/pipeline     # C · tuanhieu1162004-hub
cp .env.example .env            # điền key của mình
python -m unittest discover -s tests -v   # phải OK trước khi bắt đầu code
```

Trong buổi:
```bash
git add env/ && git commit -m "env: make_db theo seed"    # chỉ add thư mục của mình, KHÔNG dùng `git add .`
git fetch origin && git rebase origin/main                 # lấy code mới của người khác
python -m unittest discover -s tests -v                    # test xanh rồi mới push
git push -u origin feat/env                                # rồi mở PR vào main
```

- Nhánh riêng: `feat/env` (A), `feat/verifier` (B), `feat/pipeline` (C). Mỗi người chỉ sửa thư mục của mình (mục 2).
- Merge vào `main` ở mỗi mốc (M1, M2, trước T+85) bằng PR nhỏ hoặc merge trực tiếp nếu nhóm đồng ý. Ai merge trước thì người sau `git fetch && git rebase origin/main`.
- Cần sửa `common/` (vd thêm một field)? Một người làm PR riêng chỉ sửa `common/`, cả nhóm duyệt, merge ngay, hai người còn lại rebase. Không sửa `common/` lẫn trong nhánh tính năng.
- `data/tasks.jsonl` và `data/tasks_dropped.jsonl` do A commit (B và C cần để làm việc); phần còn lại của `data/` và `dataset/` chỉ do C commit, để tránh conflict file JSONL lớn. A và B gửi file shard cho C (qua nhánh riêng hoặc chat), không commit thẳng.
- **Không commit `.env` hay key.** Trước mỗi lần push, chạy `git status` để chắc `.env` không có trong danh sách. Nếu lỡ push key: thu hồi (revoke) key đó ngay trên trang của provider, xoá khỏi commit chưa đủ.
- `README.md` cuối cùng chỉ do A sửa. B và C viết vào `notes/verifier.md` và `notes/data.md`.
- Commit message ngắn, có tiền tố: `env:`, `verifier:`, `gen:`, `docs:`.

---

## 8. Chuẩn bị trước buổi (mỗi người)

- Python ≥ 3.10 (dự án chỉ dùng stdlib). Không cần máy mạnh: model chạy trên server của provider.
- **Mỗi người tự tạo 1 API key** trên provider chính (đề xuất Groq) và 1 key dự phòng (Gemini hoặc OpenRouter). Không chia sẻ key qua chat nhóm, không dán key vào code.
- Đọc trang rate limit / free tier của provider để biết mỗi key được bao nhiêu request/phút và /ngày. Ghi lại để tính `--sleep` và số shard.
- Thử một request bằng `curl` trước buổi để chắc key chạy được.
- (Tuỳ chọn, dự phòng) Một người cài [Ollama](https://ollama.com) và tải sẵn một model nhỏ, phòng khi cả hai provider đều bị chặn rate limit giữa buổi. Client không cần sửa, chỉ đổi `.env`.
- Đọc trước trong guide (`guide/index.html`): trang "Tự phá verifier", "Bao nhiêu lượt là đủ", "Báo số trung thực". Đọc thêm ★: τ-bench (chấm bằng state cuối của DB, rất gần đề này) và "Demystifying evals for AI agents".

---

## 9. Rủi ro và cách xử lý

| Rủi ro | Xử lý |
|---|---|
| Model quá giỏi (p > 0.85): **hay gặp với model API** | Chọn model nhỏ nhất của provider, tăng tỉ lệ template hard, hoặc tăng temperature. Nếu toàn FAIL, chạy reference SQL trước để chắc task không hỏng. |
| Bị rate limit (429) / hết quota ngày | Retry + backoff, `--sleep`, chia shard cho 3 key. Vẫn hết thì chuyển provider dự phòng **cho toàn bộ lần chạy** (không trộn 2 model trong cùng một dataset, trừ khi tách riêng số liệu) hoặc giảm xuống 40 task × k=3. Ghi rõ trong README. |
| Provider bỏ qua `seed`, chạy lại ra khác | Đã lưu output thô; README ghi "dataset tái tạo từ `data/generations.jsonl`, sinh lại sẽ cho số gần giống chứ không giống hệt". |
| Lộ API key | `.env` trong `.gitignore`, không in key ra log; lộ thì revoke ngay. |
| Dùng OpenAI (trả phí) | Lab yêu cầu miễn phí: chỉ dùng nếu có credit sẵn, chọn model rẻ nhất, ghi rõ trong README. Ưu tiên provider có free tier. |
| A trễ M1 | B và C vẫn làm tiếp với DB tự tạo và MockLLM. A push `db.py` trước, template sau. |
| Model không trả đúng khối ```` ```sql ```` | Ghi tỉ lệ `no_sql` vào số liệu (đây là kết quả thật). Có thể sửa prompt một lần, ghi cả hai phiên bản. |
| Hết giờ | Nộp những gì đang có, README ghi rõ phần nào chưa chạy. Theo RUBRIC, báo đúng thì không bị trừ. |

---

## 10. Definition of done (đối chiếu RUBRIC)

- [x] **Code**: `python run_all.py --mock` chạy được trên clone sạch, không cần key; `python run_all.py --k 4` (với `.env`) sinh lại được; `python run_all.py --from-generations` chấm lại dataset từ output đã lưu mà không gọi API.
- [x] **Bảo mật**: `.env.example` có trong repo, `.env` không có; `git log -p | grep -i "api_key"` không ra key thật.
- [x] **Verifier**: chấm bằng code, có test cho từng attack, có version v1 → v2 → v3 (v3 thêm 5 snapshot ẩn sau audit).
- [x] **Tự thử lừa**: `redteam_report.json` có đủ 8 mục, ghi rõ cái lọt / cái bị chặn / cách vá / đã chấm lại.
- [x] **Dataset**: `kept.jsonl`, `rejected_samples.jsonl` (có `reason`), `stats.json`.
- [x] **Số liệu**: mọi con số trong README có trong `stats.json`, `redteam_report.json` hoặc `audit_summary.json`; có model tag, temperature, k, ngày chạy; có kết quả audit x/30. Audit: Claude Code chấm sơ bộ, Than Duc Trung (A) xác nhận 30/30 dòng.
- [x] **README một trang** (mẫu ở mục 11), có một dòng ghi nhóm đã dùng AI coding assistant.

---

## 11. Khung README nộp bài

```markdown
# Text-to-SQL trên DB bán hàng: environment + verifier + dataset
Nhóm: DucTrung611, gitchung-mmm, tuanhieu1162004-hub

## Làm gì
1–2 câu: task, environment, provider + model.

## Verifier kiểm gì / không kiểm gì
- Kiểm: 1 câu SELECT, read-only, ≤2s, kết quả khớp reference trên 3 snapshot (multiset, làm tròn 2 số).
- Không kiểm: SQL có "hợp lý" không; query đúng tình cờ trên cả 3 snapshot vẫn PASS.

## Số liệu  (từ dataset/stats.json, chạy ngày …)
Provider …, model …, temperature …, k = …, N task = … (đã loại … task không hợp lệ)
Sinh … lượt (… lỗi API, không tính vào pass rate) → PASS … (…%) → sau dedupe giữ …
Theo độ khó: easy …/…, medium …/…, hard …/…
Task có cả PASS và FAIL: …/…  ·  toàn FAIL: …  ·  toàn PASS: …
Lý do FAIL: wrong_result …, sql_error …, no_sql …, …
Audit tay: đồng ý với verifier …/30, ca lệch: …

## Đã thử lừa verifier
Bảng 8 attack: kết quả ở v1 → v2, đã chấm lại pool.

## Còn thiếu / giới hạn
Chỉ 1 schema, câu hỏi theo template (ít đa dạng), chỉ một model, …

## Chạy lại
python run_all.py --mock                # kiểm pipeline, không cần key
python run_all.py --from-generations    # chấm lại từ output đã lưu, không gọi API
cp .env.example .env  # điền LLM_API_KEY, LLM_MODEL
python run_all.py --k 4                 # sinh lại (API không deterministic: số sẽ gần giống)

Có dùng AI coding assistant (Claude Code) để hỗ trợ viết code; nhóm tự giải thích được verifier.
```
