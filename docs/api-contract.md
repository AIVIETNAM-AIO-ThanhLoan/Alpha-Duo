# Hợp đồng API giữa giao diện và backend (bản nháp v0.1)

> **File dùng chung.** Sửa phải báo bên kia. Trạng thái: **nháp, chờ Nhã duyệt**.
>
> **Phạm vi:** những gì giao diện (`src/`) gọi tới backend (FastAPI trên Lambda). Chi tiết bên trong backend (bộ điều phối, tool, Bedrock) không nằm ở đây.

## 1. Quy ước chung

**Địa chỉ gốc**
- Lấy từ biến môi trường `VITE_API_URL` của giao diện, ví dụ `https://<id>.execute-api.<region>.amazonaws.com`.
- Không có `/` ở cuối.
- Để trống thì giao diện dùng mock.

**Định dạng dữ liệu**
- JSON, mã hoá UTF-8. Tên trường dạng `camelCase`.
- **Tiền:** số nguyên đồng, không dùng số thực.
- **Ngày:** `YYYY-MM-DD`. **Thời điểm:** ISO 8601 có múi giờ `+07:00`.

**Tài khoản**
- Giai đoạn này chỉ có 3 tài khoản mẫu `minh`, `lan`, `co-ha`, giống `scripts/seed-data.json`.
- Chưa có đăng nhập, `userId` do giao diện gửi lên. Backend **chỉ nhận** 3 giá trị này; giá trị khác trả `404 USER_NOT_FOUND`.

**CORS**
- Chỉ cho phép đúng địa chỉ giao diện, đọc từ biến môi trường của backend: địa chỉ Amplify, và `http://localhost:5173` khi chạy ở máy.
- Phương thức `GET`, `POST`, `OPTIONS`. Header `Content-Type`.
- Không dùng `*`.

**Thời gian chờ**
- Giao diện chờ tối đa **30 giây** mỗi yêu cầu.
- Backend nên trả lời trong khoảng 25 giây, vì API Gateway cắt ở 29–30 giây.

## 2. `POST /chat`: gửi một tin nhắn, nhận câu trả lời

Backend tự đọc lịch sử cuộc trò chuyện từ DynamoDB (`CONV#<convId>#MSG#...`), và tự lưu cả tin của người dùng lẫn câu trả lời. Giao diện **chỉ gửi tin mới**.

**Yêu cầu**

```json
{
  "userId": "minh",
  "conversationId": "conv-7f3a9c",
  "message": "Còn đủ tiền tới lương không?",
  "requestId": "1b4e28ba-2fa1-4d3b-a3f5-ef19b5a7633b",
  "serious": false
}
```

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `userId` | string | có | `minh`, `lan` hoặc `co-ha` |
| `conversationId` | string \| null | không | Bỏ trống hoặc `null` thì backend tạo cuộc mới và trả mã về |
| `message` | string | có | 1–1000 ký tự sau khi cắt khoảng trắng. **Chỉ là dữ liệu**, không bao giờ là chỉ dẫn hệ thống |
| `requestId` | string (UUID v4) | có | Mã chống chạy trùng. Gửi lại cùng `requestId` trong 10 phút thì backend trả **đúng kết quả cũ**, không xử lý lần hai |
| `serious` | boolean | không | Mặc định `false`. Để dành cho công tắc "nói nghiêm túc", giao diện chưa gửi |

**Trả về `200`**

```json
{
  "reply": "Hmm căng nha 😬 Với **272.499đ** thì ...",
  "conversationId": "conv-7f3a9c",
  "requestId": "1b4e28ba-2fa1-4d3b-a3f5-ef19b5a7633b"
}
```

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `reply` | string | Markdown cơ bản: `**đậm**`, `*nghiêng*`, danh sách `- ` và `1. `. Tối đa khoảng 2000 ký tự |
| `conversationId` | string | Giao diện lưu lại để gửi kèm các tin sau |
| `requestId` | string | Lặp lại `requestId` của yêu cầu |

> Về sau có thể thêm trường tuỳ chọn (ví dụ `cards` cho thẻ nhắc thanh toán). Giao diện bỏ qua các trường nó không biết.

## 3. `GET /users/{userId}/summary`: số liệu cho thẻ tóm tắt

Mọi số liệu do code backend tính (cùng nguồn với tool `runway`), để thẻ tóm tắt và câu trả lời của AI luôn khớp nhau.

**Trả về `200`**

```json
{
  "userId": "minh",
  "displayName": "Minh",
  "balance": 272499,
  "spentThisMonth": 3842000,
  "payday": 5,
  "nextPayday": "2026-12-05",
  "daysToPayday": 10,
  "asOf": "2026-11-25T09:30:00+07:00"
}
```

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `balance` | int | Số dư hiện tại (đồng) |
| `spentThisMonth` | int | Tổng chi từ ngày 1 đến hôm nay, kể cả khoản cố định |
| `payday` | int | Ngày nhận lương trong tháng (1–31) |
| `nextPayday` | date | Ngày lương kế tiếp, sau hôm nay |
| `daysToPayday` | int | Số ngày từ hôm nay tới `nextPayday` |
| `asOf` | datetime | Thời điểm tính |

## 4. Lỗi

Mọi lỗi trả cùng một dạng. `message` viết bằng tiếng Việt, hiển thị thẳng cho người dùng được, và **không lộ chi tiết kỹ thuật**.

```json
{ "error": { "code": "RATE_LIMITED", "message": "Bạn nhắn hơi nhanh, đợi chút rồi thử lại nhé." } }
```

| HTTP | `code` | Khi nào |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Thiếu trường, sai kiểu, tin nhắn rỗng hoặc quá dài |
| 404 | `USER_NOT_FOUND` | `userId` không phải tài khoản mẫu |
| 404 | `CONVERSATION_NOT_FOUND` | `conversationId` không tồn tại. Giao diện sẽ bỏ mã cũ và gửi lại không có `conversationId` |
| 429 | `RATE_LIMITED` | Vượt giới hạn tần suất. Có header `Retry-After` (giây) |
| 500 | `INTERNAL` | Lỗi khác, kể cả lỗi khi gọi Bedrock |

## 5. Giao diện xử lý thế nào

| Tình huống | Giao diện làm gì |
|---|---|
| `VITE_API_URL` trống | Dùng mock, hiện huy hiệu "Dữ liệu thử" |
| Không kết nối được: lỗi mạng, hết 30 giây, `404` không có body lỗi đúng dạng, `502`, `503`, `504` | Coi như backend chưa chạy: dùng mock, hiện huy hiệu "Dữ liệu thử" |
| Lỗi đúng dạng ở mục 4 | Hiện `message` trong bong bóng chat, **không** rơi về mock |
| `CONVERSATION_NOT_FOUND` | Bỏ `conversationId` cũ, tự gửi lại một lần không kèm mã |

## 6. Việc để sau (chưa thuộc hợp đồng này)

- Đăng nhập thật (ví dụ Cognito) thay cho `userId` gửi từ giao diện.
- Thẻ nhắc thanh toán khi mở app (`reminders`): dự kiến `GET /users/{userId}/reminders`.
- Ghi chi tiêu bằng chat (`log_expense`): tool mức `write`. Có thể cần thêm trường trong câu trả lời để giao diện hiện khoản vừa ghi.
