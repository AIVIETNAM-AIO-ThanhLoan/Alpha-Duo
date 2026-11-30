# ADR 0004: Chống chạy trùng và giới hạn tần suất ngay trong bảng chính

- Ngày ghi: 30/11/2026
- Trạng thái: đang áp dụng

## Bối cảnh

- Mỗi câu chat gọi Bedrock và tốn tiền, trong khi ngân sách chỉ 20$. Người dùng bấm lại hoặc mạng chập chờn không được làm một tin chạy hai lần.
- Ghi lời nhắc hai lần cùng yêu cầu không được tạo hai khoản.
- Lambda chạy nhiều bản song song, nên trạng thái không giữ trong bộ nhớ được.
- Dự án không tạo tài nguyên chạy 24/7.

## Quyết định

Dùng chính bảng `ViBan`, thuộc tính TTL `expiresAt`, dưới `PK` của từng người.

**Chống chạy trùng (`REQ#`), giữ 10 phút**
- Giành `requestId` bằng `PutItem` có điều kiện. Đã xong: trả kết quả cũ. Đang chạy: chờ trong hạn thời gian của yêu cầu. Bị lỗi hoặc hết hạn: được chạy lại.
- Chat dùng `REQ#<requestId>`. Lời nhắc thêm tên thao tác (và `recurId` với sửa, xoá) vào khoá, vì giao diện dùng chung một `requestId` cho lưu rồi xoá.
- DynamoDB có thể dọn muộn nên code tự so `expiresAt`.

**Giới hạn tần suất (`RATE#`): 10 lần/phút và 200 lần/ngày mỗi người**
- Đếm bằng một `UpdateItem` có điều kiện (nguyên tử), theo phút và ngày giờ Việt Nam. Chat và ghi lời nhắc đếm riêng.
- Chỉ đếm yêu cầu được xử lý thật; gửi lại yêu cầu đã có kết quả thì không.

Ngoài ra API Gateway chặn chung 5 yêu cầu/giây, dồn tối đa 10.

## Hệ quả

- Không thêm dịch vụ, không thêm chi phí cố định; bản ghi cũ tự dọn.
- **Mặt trái:**
  - Một yêu cầu chat ghi thêm bốn lần (giành `REQ`, hai bộ đếm, lưu kết quả) trên bảng chỉ có 5 WCU; nhiều người dùng cùng lúc có thể bị throttle.
  - Cửa sổ cố định: cuối phút này và đầu phút sau có thể lọt 20 lần trong thời gian ngắn.
  - Nếu Lambda chết giữa chừng, `REQ` kẹt ở `pending` tới khi hết 10 phút; gửi lại cùng `requestId` trong lúc đó bị chờ rồi báo lỗi.
  - Không so nội dung: cùng `requestId` mà nội dung khác vẫn nhận kết quả cũ.
  - Chưa có đăng nhập, nên giới hạn theo `userId` do bên gọi gửi lên: người lạ có thể dùng hết lượt của một tài khoản mẫu.
  - Với chat, `userId` không tồn tại vẫn để lại bản ghi `REQ` và `RATE` tới khi TTL dọn (không gọi model).

## Phương án đã loại

- **Redis/ElastiCache:** hợp với bộ đếm, nhưng là thêm một dịch vụ phải vận hành; cụm chạy 24/7 trái ràng buộc dự án.
- **Bảng DynamoDB riêng:** tách được tải, nhưng thêm tài nguyên và phải chia mức đọc ghi miễn phí.
- **Chỉ dùng throttling của API Gateway:** đếm chung cả API, không theo người, không chống chạy trùng.
- **Đếm trong bộ nhớ Lambda:** các bản chạy song song không thấy nhau, và mất khi Lambda khởi động lại.
