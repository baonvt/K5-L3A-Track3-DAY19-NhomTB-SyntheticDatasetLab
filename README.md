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

Environment hiện mô phỏng một máy và thời lượng theo slot cố định. Các số trên đo verifier và khả năng giải của task bằng bộ giải đối chứng. Tỉ lệ PASS của model và dataset sẽ được đo ở phần sinh dữ liệu.
