# Phân công Loan và Nhã (24/11 đến 30/11/2026)

Hướng sản phẩm: trợ lý cá nhân hoá lịch trình tài chính riêng tư (bao giờ hết tiền, khoản cố định, nhắc thanh toán), phong cách Gen Z theo từng người. Quy ước kỹ thuật nằm trong `CLAUDE.md`. File này chỉ nói ai làm gì và khi nào.

## Nguyên tắc chia
- Loan thiên về giao diện và "bộ não" (prompt, phong cách, tình huống thử). Nhã thiên về AWS và lõi backend. Mỗi bên sở hữu thư mục của mình, bên kia không sửa nếu chưa báo.
- Chia theo khối lượng, không theo số đầu việc. Con số giờ bên dưới là **ước lượng của mình**, hai bạn chỉnh lại sau khi làm thử một việc.
- Việc ở giữa (hợp đồng API, tool) chia cho đều: Nhã làm phần phức tạp về hạ tầng và an toàn, Loan nhận các tool nhỏ viết bằng Python để backend không dồn hết một người.
- Mỗi PR do người kia duyệt (dưới 300 dòng, mỗi PR một việc). Duyệt là cách cả hai hiểu toàn bộ hệ thống.

## Quyền sở hữu
| Phần | Chủ | Ghi chú |
| --- | --- | --- |
| `src/` giao diện | Loan | Nối `VITE_API_URL`, biểu đồ, thẻ nhắc |
| `backend/app/prompts/`, phong cách Gen Z, `scenarios.json` | Loan | Gồm cả ca không được đùa |
| `backend/app/modules/profile`, `log_expense` (ghi chi tiêu bằng chat) | Loan | Tool nhỏ, theo khuôn mẫu |
| `backend/app/domain`, `application`, `adapters` | Nhã | Điều phối, registry, an toàn, Bedrock, DynamoDB |
| `backend/app/modules/runway`, `recurring_expenses`, `reminders` | Nhã | Hàm thuần trong `domain/` kèm test |
| `template.yaml`, `.github/workflows/`, AWS Budgets, Amplify | Nhã | |
| Hợp đồng API, `docs/adr/`, `docs/data-model.md` | Cả hai | Sửa phải báo |

## Giai đoạn 1: đến hết 27/11
Mốc cuối giai đoạn: trên bản deploy thật, "còn đủ tiền tới lương không?" trả lời đúng số, đúng phong cách của từng tài khoản mẫu.

| Ngày | Nhã | Loan |
| --- | --- | --- |
| 24/11 (tối) | Repo, khung SAM, AWS Budgets (10$ và 15$), kiểm tra quyền Bedrock và khu vực có model | Chép `CLAUDE.md` vào repo, giao diện chạy với mock, viết nháp hợp đồng API |
| 25/11 | `domain/` kiểu dữ liệu, bảng DynamoDB, adapter, nạp dữ liệu mẫu; bộ điều phối + registry | Prompt hệ thống v1 với phong cách Gen Z cho 3 tài khoản; nối giao diện vào API; bộ tình huống thử chung |
| 26/11 | Kiểm tra đầu vào tool, adapter Bedrock; `recurring_expenses` và `runway` kèm test | Biểu đồ số dư và thẻ tóm tắt; tình huống thử cho `runway` và `recurring_expenses`; tool `profile` bản đầu (nhập tay) |
| 27/11 | Lớp an toàn: xác nhận, giới hạn tần suất, chống chạy trùng, log; CI xanh; deploy | Thử trên điện thoại với bản deploy thật; chạy tình huống thử AI một lần; sửa prompt |

## Giai đoạn 2: 28/11 đến 30/11
| Ngày | Nhã | Loan |
| --- | --- | --- |
| 28/11 | `reminders` (nhắc khi mở app): handler, test | `log_expense` (ghi chi tiêu bằng chat), thẻ nhắc trên giao diện |
| 29/11 | Test chống tiêm lệnh qua tin nhắn; kiểm tra chi phí AWS; **đóng băng tính năng** | `profile` học thói quen; chạy toàn bộ tình huống thử, ghi chi phí; thử trên điện thoại |
| 30/11 | Sửa lỗi chặn, kiểm tra ngân sách còn đủ cho ban giám khảo | Tài liệu mô tả sản phẩm, video demo; nộp bài |

## Khối lượng ước lượng (giờ)
| | Loan | Nhã |
| --- | --- | --- |
| Giai đoạn 1 | khoảng 17 | khoảng 20 |
| Giai đoạn 2 | khoảng 12 | khoảng 10 |
| Tổng | khoảng 29 | khoảng 30 |

Nhã nặng hơn ở giai đoạn 1 vì hạ tầng và an toàn; Loan nặng hơn ở giai đoạn 2 vì tài liệu, demo và kiểm thử. Nếu sau ngày 26 một bên trễ rõ rệt, bên kia nhận bớt việc nhỏ (ví dụ `log_expense`) thay vì để dồn.

## Cách phối hợp
- Mỗi ngày 10 phút chốt: hôm qua xong gì, hôm nay làm gì, đang vướng gì.
- Việc đụng vào file của người kia: nhắn trước, rồi mở PR để họ duyệt.
- Câu hỏi còn mở cần Nhã trả lời ngày 24/11: một Lambda hay mỗi tool một Lambda (đề xuất: một Lambda, tách sau); khu vực và model Bedrock có dùng được không; Nhã quen Python tới đâu (Loan đã chọn Python và FastAPI).
- Mặc định không làm: tool cảnh báo giao dịch lạ, nhắc chủ động bằng EventBridge. Chỉ làm khi cả hai đồng ý và đã xong phần bắt buộc.
