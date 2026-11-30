# ADR 0004: Xoá lời nhắc là xoá mềm

- Ngày ghi: 30/11/2026
- Trạng thái: đang áp dụng

## Bối cảnh

- Lời nhắc là bản ghi `RECUR`. Người dùng xoá qua `DELETE /users/{userId}/reminders/{recurId}`, gồm cả khoản mẫu lẫn khoản tự thêm (mã `u-<requestId>`).
- Cùng một yêu cầu có thể được gửi lại (bấm lại, mạng chập chờn) hoặc chạy lại sau khi lần đầu lỗi giữa chừng.
- Lần đến hạn quá hạn nằm ở bản ghi `REMIND` riêng. Nếu bản ghi `RECUR` biến mất, code không còn biết khoản đó đã bị xoá và `REMIND` quá hạn **hiện lại** trên thẻ.

## Quyết định

Xoá bằng một `UpdateItem` có điều kiện:

- đặt `active = false` và `deletedBy = <requestId>`;
- với bản ghi mã `u-…`, thêm `expiresAt` = lúc xoá cộng 30 ngày để TTL của DynamoDB tự dọn;
- bản ghi khác (khoản mẫu) không có `expiresAt` và được giữ lại, để `REMIND` quá hạn của nó không hiện lại.

Điều kiện: bản ghi tồn tại và còn hoạt động, hoặc đã bị chính `requestId` này xoá.

## Hệ quả

- **Chạy lại an toàn:** nếu lần đầu đã xoá nhưng lỗi trước khi lưu kết quả, chạy lại cùng `requestId` vẫn thành công nhờ `deletedBy`. Yêu cầu xoá khác nhận `404 REMINDER_NOT_FOUND`.
- API không cần quyền `DeleteItem`.
- Dữ liệu còn để khôi phục bằng tay (khoản `u-…` đến khi TTL dọn). **Chưa có chức năng hoàn tác** trong API hay giao diện.
- Giới hạn 50 chỉ đếm khoản đang hoạt động, nên xoá một khoản là có chỗ thêm khoản mới.
- **Mặt trái:** bản ghi còn nằm trong bảng sau khi người dùng bấm xoá, gồm cả tên do người dùng gõ: ít nhất 30 ngày với khoản `u-…` (TTL dọn có thể trễ), không thời hạn với khoản khác. Nếu sau này cần xoá hẳn dữ liệu cá nhân theo yêu cầu thì phải làm thêm.
- Mọi chỗ đọc `RECUR` phải nhớ bỏ qua `active = false`, và các bản ghi đã xoá vẫn tốn dung lượng đọc.

## Phương án đã loại

- **Xoá vật lý ngay (`DeleteItem`):** đơn giản và sạch hơn, nhưng `REMIND` quá hạn của khoản đó hiện lại, không phân biệt được "chạy lại" với "không có", và cần thêm quyền xoá.
- **Đặt TTL cho mọi bản ghi đã xoá:** khoản mẫu bị dọn sau 30 ngày thì `REMIND` quá hạn của nó hiện lại.
