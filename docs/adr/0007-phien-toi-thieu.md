# ADR 0007: Phiên tối thiểu thay cho userId tự khai

- Ngày ghi: 02/12/2026
- Trạng thái: đang áp dụng (Nhã đã đồng ý)

## Bối cảnh

- Trước đây giao diện gửi `userId` trong đường dẫn hoặc body, và backend tin luôn. Ai sửa yêu cầu cũng đọc hay ghi được dữ liệu của tài khoản khác.
- Chưa có đăng nhập thật; chỉ có 3 tài khoản mẫu.

## Quyết định

- `POST /session { userId }` cấp một token ngẫu nhiên (32 byte) cho tài khoản mẫu, sống 12 giờ.
- DynamoDB chỉ lưu **mã băm SHA-256** của token: bản ghi `SESSION#<hash>`, xoá bằng TTL `expiresAt`. Lộ bảng cũng không dùng lại được token.
- Mọi API khác lấy người dùng **từ token** (`Authorization: Bearer`). `userId` trong đường dẫn hay body chỉ còn để đối chiếu: khác thì `403 FORBIDDEN`.
- Kiểm tra đặt một chỗ: dependency `session_user`, gắn cho cả nhóm route `/users/{user_id}/…` khi `include_router`. Route mới thêm sau cũng phải gắn.
- Chọn lưu DynamoDB thay vì token ký HMAC: không cần khoá bí mật mới trong `template.yaml` và GitHub Secrets, thu hồi được, đổi lại mỗi yêu cầu thêm một lần `GetItem`.

## Hệ quả

- Không còn sửa `userId` giữa chừng để đọc hay ghi tài khoản khác trong cùng phiên.
- **Giới hạn:** ai cũng xin được token cho bất kỳ tài khoản mẫu nào, vì chưa có đăng nhập. Muốn chặn hẳn thì phải có đăng nhập thật (ví dụ Cognito), và chỉ cần đổi `POST /session`.
- Giao diện giữ token trong bộ nhớ; tải lại trang thì xin token mới.
- Thêm `Authorization` vào CORS.
