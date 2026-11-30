# ADR 0002: Dùng Amazon Nova Pro làm model chạy thật

- Ngày ghi: 30/11/2026
- Trạng thái: đang áp dụng

## Bối cảnh

- App gọi model qua Amazon Bedrock Converse API, có tool use. Ngân sách AWS là 20$.
- Lambda chạy bằng role có sẵn, role này không có quyền gọi Claude (ADR 0001, `0001-lambda-dung-role-co-san.md`).
- Các model Claude đã thử đều không dùng được trên bản deploy (`backend/DEPLOY.md`, mục 3.1): Sonnet 4.6 gọi được bằng user deploy nhưng role của Lambda không có quyền; Haiku 4.5 thiếu quyền AWS Marketplace; các bản khác không có cho tài khoản này hoặc ở trạng thái Legacy.
- Thử giọng có chấm số liệu (`docs/quan-ly-chi-phi.md`): Nova Lite đạt 2–3/11 và chép sai số tiền; Nova Pro đạt Lan 10/11, Cô Hà 7/10, Minh 7/11.

## Quyết định

- Model mặc định: **Amazon Nova Pro** (`apac.amazon.nova-pro-v1:0`), đặt ở tham số `BedrockModelId`.
- Dự phòng rẻ hơn: **Amazon Nova Lite** (`apac.amazon.nova-lite-v1:0`). Đổi bằng cách deploy lại với tham số khác, không sửa code.
- Để model ít phải tự đọc số, tool `runway` từ bản 2.1.0 trả sẵn ba câu tiếng Việt (`paydayLabel`, `brokeLabel`, `shortfallLabel`) do code dựng, và mô tả tool yêu cầu chép nguyên văn.

**Claude Code chỉ là công cụ nhóm dùng để viết code, không phải model chạy khi người dùng trò chuyện.**

## Kết quả thử

Thử tay ngày 30/11/2026, câu hỏi về số ngày tới lương (`backend/DEPLOY.md`, mục 3.1):

| Lúc thử | Kết quả |
|---|---|
| Trước khi thêm label | 3/5 lần đúng (2 lần đọc nhầm ngày lương 05/12 thành 5 ngày) |
| Sau khi thêm label, trên stack thật | Minh 5/5 đúng "10 ngày", Lan 3/3 đúng "15 ngày" |

Mẫu nhỏ, **chưa phải kiểm chứng đầy đủ**.

## Hệ quả

- Số liệu do code tính; model chọn tool và diễn đạt.
- **Mặt trái:** model vẫn có thể không chép nguyên văn label. **Chưa có lớp chặn ở code** so số trong câu trả lời với kết quả tool, nên số sai vẫn có thể tới người dùng.
- Câu chép nguyên văn làm phần số liệu giống nhau ở mọi người dùng; cá nhân hoá nằm ở phần còn lại của câu.
- Nova Pro đắt hơn Nova Lite.
- Mỗi lần đổi model hay prompt phải chạy lại bộ tình huống thử với đúng model sẽ demo.

## Phương án đã loại

- **Claude qua Bedrock:** không gọi được từ Lambda trong tài khoản này.
- **Nova Lite làm mặc định:** rẻ hơn nhưng chép sai số tiền, lỗi nghiêm trọng với trợ lý tài chính.
- **Model lớn hơn:** không cần cho bài toán này (`docs/quan-ly-chi-phi.md`).
