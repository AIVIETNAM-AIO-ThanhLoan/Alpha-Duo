# ADR 0006: Tool chỉ gợi ý lời nhắc, người dùng bấm mới tạo

- Ngày ghi: 02/12/2026
- Trạng thái: đang áp dụng

## Bối cảnh

- Tool `split_bill` ("đi ăn 4 đứa 1tr2, mình trả hết") cần tạo lời nhắc đòi tiền vào ngày hẹn.
- Tool của AI chỉ có quyền đọc (`FinanceReader`). Quyền ghi lời nhắc chỉ có ở API, qua bước kiểm tra, giới hạn tần suất và chống chạy trùng (ADR 0005).
- Lời nhắc là bản ghi `RECUR`, và mọi dự báo trừ các khoản này khỏi số dư. Tiền bạn bè nợ mình mà lưu như vậy thì app sẽ tưởng người dùng sắp mất tiền.

## Quyết định

1. **Tool chỉ gợi ý.** Output của tool có thể cài `reminder_suggestion()`. Lõi chuyển gợi ý này ra phản hồi `/chat` (`suggestedReminder`) mà không ghi gì. Giao diện hiện thẻ có nút; người dùng bấm thì giao diện gọi `POST /users/{userId}/reminders` như khi tự thêm lời nhắc.
2. **Thêm loại lời nhắc `kind`.** `pay` (mặc định, giữ nghĩa cũ) và `collect` (tiền người khác nợ mình). DynamoDB chỉ ghi `kind` khi là `collect`. Hàm `payable()` trong domain lọc bỏ `collect` trước khi dự báo; tool `recurring_expenses` và `upcomingTotal` cũng bỏ qua loại này.

## Hệ quả

- Tool vẫn mức `read`; AI không tự ghi được gì, quyền quyết định nằm ở người dùng (quy tắc an toàn số 2).
- Không cần thêm quyền DynamoDB cho tool, không đổi luồng chống chạy trùng của `/chat`.
- **Mặt trái:** gợi ý không được lưu cùng `requestId` của `/chat`. Gửi lại đúng yêu cầu đó nhận câu trả lời cũ nhưng mất thẻ gợi ý.
- Phản hồi cũ giữ nguyên dạng: `kind` và `suggestedReminder` chỉ xuất hiện khi có giá trị.
- Chưa có thao tác "đã nhận tiền"; người dùng xoá lời nhắc khi bạn đã trả.
- **Bổ sung 02/12/2026:** cùng cơ chế dùng cho thử thách tiết kiệm. Tool `savings_challenge` chỉ soạn bản nháp (`ChallengeDraft`); phản hồi `/chat` có `suggestedChallenge`, người dùng bấm "Bắt đầu" thì app gọi `POST /users/{userId}/challenge`.
