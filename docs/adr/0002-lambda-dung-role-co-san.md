# ADR 0002: Lambda dùng IAM role có sẵn

- Ngày ghi: 30/11/2026
- Trạng thái: đang áp dụng

## Bối cảnh

- Tài khoản AWS của dự án là sandbox. User deploy (Hackathon) không có quyền `iam:CreateRole`, nên `sam deploy` không tạo được role riêng cho Lambda như bản template trước.
- Tài khoản có sẵn role `hackathon-bedrock-lambda`, tin cậy `lambda.amazonaws.com`, với quyền:
  - Bedrock: chỉ các model `amazon.nova-*` và `titan-embed` (phần `titan-embed` theo ghi nhận của người deploy; app không dùng), không có Claude;
  - CloudWatch Logs: ghi log;
  - DynamoDB: trên **mọi bảng** trong tài khoản.

## Quyết định

`template.yaml` không tạo role. Lambda nhận role có sẵn qua tham số `ExecutionRoleArn`, dạng `arn:aws:iam::<ACCOUNT_ID>:role/hackathon-bedrock-lambda`. Tham số không có giá trị mặc định; số tài khoản thật không nằm trong repo.

Vì quyền IAM rộng hơn mức cần, nguyên tắc ít quyền nhất được ép ở tầng code:

- **Phạm vi theo người dùng:** adapter DynamoDB được tạo cho một người và gắn cứng `PK = USER#<userId>` (`UserScope` cho chat, `WriteScope` cho ghi lời nhắc).
- **Tool chỉ đọc:** tool chỉ nhận `ToolContext` với cổng `FinanceReader` (không có hàm ghi). `user_id` không nằm trong đầu vào của tool, nên AI không chọn được dữ liệu của ai. Ghi lời nhắc chỉ đi qua API.
- **Ranh giới lớp:** import-linter chặn `modules`, `application`, `domain` import `adapters`, `boto3` hay `fastapi`, nên tool không đi tắt vào bảng được mà vẫn qua bước kiểm tra này.

## Hệ quả

- Deploy được trong sandbox mà không cần quyền tạo role.
- **Mặt trái:** đây là kiểm soát bù, **không thay thế được IAM thu hẹp**. Nếu code có lỗ hổng hoặc một thư viện bị chiếm, IAM không ngăn được việc đọc ghi các bảng khác trong tài khoản.
- import-linter là kiểm tra tĩnh, không phải hàng rào lúc chạy.
- Phạm vi theo người dùng không thay cho đăng nhập: app chưa có xác thực, ai biết `userId` cũng gọi được API của người đó.
- Quyền của role nằm ngoài template, có thể đổi mà repo không biết.
- **Khi có quyền tạo role:** template nên tạo role riêng, chỉ cho `GetItem`, `Query`, `PutItem`, `UpdateItem` trên đúng bảng `ViBan` và chỉ gọi đúng model đã chọn (khối `Policies` cũ còn trong lịch sử `template.yaml`).

## Phương án đã loại

- **Để SAM tạo role riêng:** đúng nguyên tắc ít quyền nhất, nhưng user deploy không có `iam:CreateRole`.
- **Chỉ dựa vào role có sẵn, không ép thêm ở code:** một tool viết sai có thể đọc hay ghi dữ liệu của người khác.
