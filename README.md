# LAB 19 · Dataset từ environment của bạn

**Dựng một environment nhỏ có verifier, rồi dùng nó để sinh và lọc một dataset của riêng bạn.**

Đề tài, công cụ, model, ngôn ngữ, cách làm: bạn chọn. Không có starter pack, không có bước bắt buộc.
Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

![Task, environment, model, verifier, dataset; thử lừa verifier trước](assets/lab19-loop.svg)

## Hai phần

1. **Environment.** Một chỗ để model làm việc, và code biết thế nào là đúng.
   Tự hỏi: code chấm được không? Model có lúc đúng lúc sai không? Lừa được verifier không?
2. **Dataset.** Cho model chạy trong đó nhiều lần, giữ những gì verifier chấp nhận.

![Nhiều lượt chạy qua verifier; giữ một phần, phần bị loại có lý do](assets/lab19-funnel.svg)

### Vì sao chọn độ khó ở giữa

Task mà model luôn đúng hoặc luôn sai cho cùng một kết quả ở mọi lượt, nên verifier không phân biệt được gì.
Hình dưới tính tỉ lệ task có cả PASS lẫn FAIL theo pass rate *p* và số lượt *k*: `1 − pᵏ − (1 − p)ᵏ`.

![Tỉ lệ task có cả PASS lẫn FAIL theo pass rate và số lượt](assets/lab19-passrate.svg)

## Nộp ba thứ, kể cả những gì không chạy

![Ba thứ cần nộp: code, dataset, README](assets/lab19-deliverables.svg)

Miễn phí, máy chấm được, đo trung thực. Không cộng điểm cho dataset lớn. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Guide tương tác

Mở [`guide/index.html`](guide/index.html) trong trình duyệt (chạy offline): định hướng hai phần, vài trang
"hiểu thêm" có tương tác, công cụ, cách nộp, **24 tài liệu đọc thêm** và hỏi đáp.

[![Guide tương tác LAB 19](assets/guide-preview.png)](guide/index.html)

## Bài làm · Xếp lịch dùng chung một máy trong phòng lab

Mỗi task yêu cầu xếp đủ các công việc theo thời lượng, khung giờ và thứ tự phụ thuộc, đồng thời tránh giờ bảo trì và các công việc khác. Bài toán mô phỏng việc đặt lịch dùng chung thiết bị. Một slot là 30 phút và có thể có nhiều lịch hợp lệ. Environment sinh task theo seed với 4, 6 hoặc 8 công việc ở mức `easy`, `medium` hoặc `hard`.

### Chạy thử

Python 3.10 trở lên, dùng thư viện chuẩn. Các lệnh dưới đây đã chạy với Python 3.12.10 trong PowerShell.

```powershell
python lab_environment.py task --seed 19 --difficulty medium
'{"start":{"J02":0,"J04":3,"J03":6,"J05":9,"J01":12,"J06":17}}' | python lab_environment.py verify --seed 19 --difficulty medium
'{"start":{"J01":-1,"J02":0,"J03":0,"J04":0,"J05":0,"J06":0}}' | python lab_environment.py verify --seed 19 --difficulty medium
python audit_verifier.py
```

Lệnh `task` in dữ liệu task và prompt dưới dạng JSON. Hai lệnh `verify` lần lượt trả `passed: true` với mã thoát 0 và `passed: false` với mã thoát 1. Verifier đọc nguyên văn câu trả lời JSON, kiểm ID và kiểu dữ liệu, sau đó kiểm khung giờ, giờ bảo trì, chồng lịch và điều kiện tiên quyết. Hai công việc có thể tiếp giáp tại cùng một mốc kết thúc và bắt đầu.

### Kết quả kiểm thử

- **21/21 ca** cho kết quả dự kiến. Verifier chấp nhận 4 lịch hợp lệ và loại 17 đầu ra sai.
- Bộ chấm đối chứng chỉ kiểm ID và kiểu dữ liệu để lọt **11/17 đầu ra sai**. Verifier hiện tại loại cả 11, gồm lịch chồng giờ, lịch sai quan hệ phụ thuộc, khóa JSON trùng và giá trị `true` thay cho số nguyên.
- Một bộ giải độc lập tìm được lịch và verifier chấp nhận ở **300/300 task**, gồm các seed `0–99` ở mỗi mức.

### Bàn giao phần sinh dataset

Trong Python, dùng `make_task(seed, difficulty)` để tạo task, gửi `build_prompt(task)` cho model rồi gọi `verify(task, raw_response)` trên câu trả lời nguyên văn. Kết quả có `passed`, `reason` và `detail` để lưu log từng lượt. Khi lưu task có thể dùng `dataclasses.asdict(task)` để giữ lại đầy đủ ràng buộc đã chấm.

Environment hiện mô phỏng một máy và thời lượng theo slot cố định. Các số trên đo verifier và khả năng giải của task bằng bộ giải đối chứng. Tỉ lệ PASS của model và dataset được đo ở phần dưới.

### Sinh và lọc dataset

[`generate_dataset.py`](generate_dataset.py) gửi `build_prompt(task)` cho model, đưa nguyên văn câu trả lời vào `verify` và ghi từng lượt ngay vào log. Lượt gọi model lỗi được ghi `status: "api_error"`, không tính là FAIL, và được gọi lại khi chạy lệnh `run` lần nữa. Lệnh `export` chỉ đọc log để tạo dataset và số liệu.

```powershell
# Key đặt trong .env (đã có trong .gitignore): OPENAI_API_KEY=...
python generate_dataset.py run --provider openai --model gpt-4o-mini --delay 1
python generate_dataset.py export
python -m unittest discover -s tests
```

Cấu hình đã chạy ngày 2026-12-03 với Python 3.14.8: seed `0–9` × `easy`/`medium`/`hard` × 4 lượt = 30 task, 120 lượt. Mỗi lượt là một tin nhắn user, không có system prompt, `temperature` 0.7. Script còn hỗ trợ `github`, `groq`, `openrouter`, `gemini` và `ollama`, nhưng các provider này **chưa được chạy**.

| File | Nội dung |
|---|---|
| [`data/runs.jsonl`](data/runs.jsonl) | 120 dòng, mỗi lượt một dòng: task ID, seed, mức khó, lượt, model, thời điểm, phản hồi gốc, `passed`, `reason`, `detail`, độ trễ |
| [`data/dataset.jsonl`](data/dataset.jsonl) | 9 mẫu giữ: prompt và câu trả lời dạng `messages`, verdict, toàn bộ ràng buộc task |
| [`data/rejected.jsonl`](data/rejected.jsonl) | 9 mẫu loại, tối đa 3 mẫu cho mỗi lý do, cùng định dạng và kèm lý do |
| [`data/stats.json`](data/stats.json) | Số liệu bên dưới, do `export` tính từ log |

**Kết quả** với `gpt-4o-mini`:

| Mức | Lượt chấm | PASS | Tỉ lệ PASS |
|---|---|---|---|
| easy | 40 | 21 | 52,5% |
| medium | 40 | 4 | 10,0% |
| hard | 40 | 0 | 0,0% |
| **Tổng** | **120** | **25** | **20,8%** |

- **120 lượt, 0 lượt lỗi API**, cả 120 lượt đều được chấm. Khoảng tin cậy Wilson 95% của tỉ lệ PASS tổng là khoảng 14,5–29,0%.
- **Giữ 9 mẫu.** 25 lượt PASS trừ đi 16 lượt trả về đúng lịch đã có cho cùng task; các lượt trùng được so theo task ID và lịch đã chuẩn hóa.
- **Loại 111 lượt**, gồm 95 lượt FAIL và 16 lượt PASS trùng. Lý do FAIL: `maintenance` 45, `job_window` 28, `overlap` 22. Không lượt nào sai định dạng JSON.
- Trong 30 task: 5 task PASS cả 4 lượt, 22 task FAIL cả 4 lượt, **3 task có cả PASS lẫn FAIL**.

Tính lại từ log mà không gọi model:

```powershell
python -c "import json; from lab_environment import make_task, verify; rows=[json.loads(l) for l in open('data/runs.jsonl', encoding='utf-8')]; print(len(rows), sum(verify(make_task(r['seed'], r['difficulty']), r['raw_response']).passed for r in rows))"
```

Lệnh này chấm lại cả 120 phản hồi gốc và in `120 25`. Kết quả chấm lại khớp `reason` đã ghi ở cả 120 dòng.

**Giới hạn của dataset**

- **Model không miễn phí.** Đề yêu cầu model miễn phí, nhưng lần chạy này dùng OpenAI API, có tính phí, vì nhóm chưa có key của provider miễn phí. Chưa chạy với model miễn phí nào.
- **Dataset nhỏ và lệch về task dễ.** 8/9 mẫu là `easy`, 1 mẫu `medium`, không có mẫu `hard`, và chỉ phủ 8 task khác nhau. Dataset không đại diện cho các task có giờ bảo trì nhiều ràng buộc.
- **Ít task ở độ khó vừa sức model.** Chỉ 3/30 task có cả PASS lẫn FAIL. Với `gpt-4o-mini`, `medium` và `hard` gần như luôn sai, nên muốn có thêm tín hiệu thì cần model mạnh hơn, nhiều lượt hơn hoặc thang độ khó mịn hơn.
- **Lý do FAIL là luật đầu tiên bị vi phạm**, theo thứ tự khung giờ → bảo trì → chồng lịch → phụ thuộc. Vì vậy số lỗi `prerequisite` bị che, và một lịch có thể vi phạm nhiều luật hơn số ghi trong log.
- **PASS chỉ có nghĩa là lịch hợp lệ**, không có nghĩa là lịch tối ưu. Chỉ dùng một model, một mẫu prompt, một mức `temperature` và một lần chạy. Lịch giống hệt nhau đã được gộp, nhưng hai lịch hợp lệ chỉ khác một slot vẫn được giữ cả hai.

Phần sinh dataset có dùng AI coding assistant (Claude Code) để viết script, test, chạy sinh dữ liệu và soạn mục này.
