# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `NhomTB`
- Lớp: `L3A`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): <https://github.com/baonvt/K5-L3A-Track3-DAY19-NhomTB-SyntheticDatasetLab>
- Task nhóm chọn: xếp lịch dùng chung một máy trong phòng lab. Mỗi task có 4, 6 hoặc 8 công việc với thời lượng, khung giờ, thứ tự phụ thuộc và giờ bảo trì; model trả lịch dạng JSON và verifier kiểm từng ràng buộc.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Nguyễn Võ Thái Bảo | 2A202603638 | Environment và Verifier |
|   2 | Nguyễn Nghiêm Khánh Tiệp | 2A202603863 | Dataset và README |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## NguyenVoThaiBao-2A202603638

### Phần việc phụ trách

Phần 1 (environment, verifier): [`lab_environment.py`](lab_environment.py), [`audit_verifier.py`](audit_verifier.py) và các mục "Bài làm", "Chạy thử", "Kết quả kiểm thử" trong [README](README.md).

### Đóng góp cụ thể

- **Environment.** `make_task(seed, difficulty)` dựng ràng buộc từ một lịch khả thi, sau đó bỏ lịch đó đi, nên task nào cũng có lời giải. Có ba mức khó: `easy` có 4 công việc, 1 quan hệ phụ thuộc, không bảo trì; `medium` có 6 công việc, 3 phụ thuộc, bảo trì 2 slot; `hard` có 8 công việc, 5 phụ thuộc, bảo trì 3 slot. `build_prompt(task)` tạo đề cho model, kèm bảng công việc và định dạng JSON bắt buộc. Có lệnh CLI `task` và `verify` để thử trực tiếp.
- **Verifier.** `verify(task, raw_response)` chấm câu trả lời nguyên văn và trả `passed`, `reason`, `detail` theo luật đầu tiên bị vi phạm:
  - JSON hợp lệ, không có khóa trùng, không có `NaN`
  - đúng một trường `start`
  - đủ và đúng ID công việc
  - giá trị là số nguyên thật, không chấp nhận `true` hay `0.0`
  - nằm trong khung giờ và trước hạn chót
  - không đè lên giờ bảo trì
  - không chồng lịch
  - đúng thứ tự phụ thuộc
- **Ca đã thử lừa.** Đối chứng với bộ chấm chỉ kiểm ID và kiểu dữ liệu: bộ chấm này cho lọt 11/17 đầu ra sai, verifier cuối loại cả 11. Ba cách lách đáng chú ý và cách vá:
  - Khóa trùng giấu slot sai: `{"J01":99,"J01":0,...}`, vì `json.loads` lấy giá trị cuối. Vá bằng `object_pairs_hook` để từ chối khóa trùng.
  - Dùng `true` thay cho số nguyên, vì `bool` là lớp con của `int`. Vá bằng `type(start) is not int`.
  - Tự thêm trường `"passed": true` vào câu trả lời. Vá bằng cách yêu cầu JSON chỉ có đúng một trường `start`.
- **Kiểm tra task giải được.** Một bộ giải độc lập trong `audit_verifier.py` tìm được lịch được verifier chấp nhận ở 300/300 task: seed `0–99` cho mỗi mức khó.

### Bằng chứng

- Commit [`53402c9`](https://github.com/baonvt/K5-L3A-Track3-DAY19-NhomTB-SyntheticDatasetLab/commit/53402c9): thêm `lab_environment.py`, `audit_verifier.py` và cập nhật README.
- Chạy lại:

  ```powershell
  python audit_verifier.py
  ```

  Lệnh này in `Audit cases: 21/21 matched expectations.`, `Invalid schedules accepted: format only 11, final 0.` và `independently solved and verified 100/100 tasks.` cho từng mức `easy`, `medium`, `hard`.
- Phần này không sinh dataset. Số lượt sinh, số mẫu giữ và số mẫu loại nằm ở mục của Người 2 và trong README.

## NguyenNghiemKhanhTiep-2A202603863

### Phần việc phụ trách

Phần 2 (sinh, chấm, lọc): [`generate_dataset.py`](generate_dataset.py), [`tests/test_generate_dataset.py`](tests/test_generate_dataset.py), thư mục [`data/`](data/) và mục "Sinh và lọc dataset" trong [README](README.md).

### Đóng góp cụ thể

- Viết script `generate_dataset.py`. Lệnh `run` tạo task bằng `make_task(seed, difficulty)`, gửi `build_prompt(task)` cho model, đưa nguyên văn câu trả lời vào `verify` và ghi từng lượt vào `data/runs.jsonl` (task ID, mức khó, model, phản hồi gốc, `passed`, `reason`, `detail`). Lượt gọi model lỗi được ghi riêng là `api_error`, không tính là FAIL, và được gọi lại khi chạy lần nữa. Lệnh `export` chỉ đọc log để tạo dataset và số liệu.
- Chạy `gpt-4o-mini` với seed `0–9` × 3 mức khó × 4 lượt: **120 lượt, 0 lượt lỗi API, 25 PASS (20,8%)**. Theo mức khó: easy 21/40, medium 4/40, hard 0/40.
- **Giữ 9 mẫu**, tức 25 lượt PASS bỏ đi 16 lịch trùng trên cùng task. **Loại 111 lượt**: 95 lượt FAIL và 16 lượt PASS trùng. Lý do FAIL: lịch rơi vào giờ bảo trì (`maintenance`) 45, ngoài khung giờ hoặc quá hạn (`job_window`) 28, chồng lịch (`overlap`) 22. Lưu 9 mẫu FAIL kèm lý do trong `data/rejected.jsonl`.
- Viết 6 test offline dùng model giả để kiểm log, xử lý lỗi API, chạy tiếp từ log, đếm số liệu và gộp mẫu trùng.
- Giới hạn đã ghi trong README: model OpenAI có tính phí, không phải model miễn phí như đề yêu cầu; dataset lệch về task dễ (8/9 mẫu là easy, không có mẫu hard); chỉ 3/30 task có cả PASS lẫn FAIL.
- Có dùng AI coding assistant (Claude Code) để viết script, test.
### Bằng chứng

- File: [`generate_dataset.py`](generate_dataset.py), [`data/runs.jsonl`](data/runs.jsonl), [`data/dataset.jsonl`](data/dataset.jsonl), [`data/rejected.jsonl`](data/rejected.jsonl), [`data/stats.json`](data/stats.json).
- Tính lại số sinh, số giữ và số loại từ log mà không gọi model:

  ```powershell
  python generate_dataset.py export
  python -m unittest discover -s tests
  ```

  `export` in lại `total_attempts` 120, `passed` 25, `kept_samples` 9, `failed_dropped` 95 và `duplicate_pass_dropped` 16. README có thêm một lệnh chấm lại cả 120 phản hồi gốc, in ra `120 25`.

