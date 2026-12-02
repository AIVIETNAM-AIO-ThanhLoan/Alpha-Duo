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
- Chưa có đăng nhập. Chọn tài khoản mẫu thì giao diện gọi `POST /session` để lấy **token phiên**; mọi API khác (trừ `/health`) phải gửi header `Authorization: Bearer <token>`. Backend **lấy người dùng từ token**, không tin `userId` trong đường dẫn hay body (ADR 0007).

**Phiên: `POST /session`**
- Body `{ "userId": "minh" }`. Trả `201 { token, userId, expiresAt }`; token sống 12 giờ.
- `userId` không phải tài khoản mẫu: `404 USER_NOT_FOUND`. Giới hạn tần suất riêng như mục 4.
- Thiếu token, token sai hoặc hết hạn: `401 UNAUTHORIZED`. Giao diện xin token mới một lần rồi gửi lại.
- `userId` trong đường dẫn `/users/{userId}/…` hoặc trong body `/chat` khác người của token: `403 FORBIDDEN`, không đọc hay ghi gì.
- Giới hạn hiện tại: ai cũng xin được token cho bất kỳ tài khoản mẫu nào, vì chưa có đăng nhập thật.

**CORS**
- Chỉ cho phép đúng địa chỉ giao diện, đọc từ biến môi trường của backend: địa chỉ Amplify, và `http://localhost:5173` khi chạy ở máy.
- Phương thức `GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS`. Header `Content-Type`, `Authorization`.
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
| `suggestedReminder` | object? | Chỉ có khi trợ lý gợi ý một lời nhắc (hiện chỉ tool `split_bill`). **Chưa lưu gì.** Dạng `{ name, amount, dueDate, kind }`, `kind` là `"collect"` (đòi tiền bạn bè) hoặc `"pay"` (gửi trả bạn). Giao diện hiện thẻ có nút; người dùng bấm thì gửi đúng bốn giá trị này tới `POST /users/{userId}/reminders` (mục 3c) với `requestId` mới. Gửi lại cùng `requestId` của `/chat` thì nhận lại câu trả lời cũ nhưng không có trường này |

Ví dụ khi có gợi ý:

```json
{
  "reply": "Mỗi người **300.000đ** nha...",
  "conversationId": "conv-7f3a9c",
  "requestId": "1b4e28ba-2fa1-4d3b-a3f5-ef19b5a7633b",
  "suggestedReminder": { "name": "Đòi tiền đi ăn", "amount": 900000, "dueDate": "2026-11-26", "kind": "collect" }
}
```

| `suggestedChallenge` | object? | Chỉ có khi tool `savings_challenge` soạn bản nháp thử thách. **Chưa tạo gì.** Dạng `{ title, keyword, targetDays, dailyAmount, savedIfComplete }`. Giao diện hiện thẻ "Bắt đầu thử thách"; người dùng bấm "Bắt đầu" thì gửi `keyword`, `targetDays`, `dailyAmount` tới `POST /users/{userId}/challenge` (mục 3d) |

> Giao diện bỏ qua các trường nó không biết.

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
  "brokeDate": "2026-11-29",
  "shortfallAtPayday": -2406071,
  "points": [
    { "date": "2026-11-25", "balance": 272499, "dueItems": [] },
    { "date": "2026-11-26", "balance": 194642, "dueItems": [] },
    { "date": "2026-11-30", "balance": -216786, "dueItems": [{ "name": "Xăng xe", "amount": 100000 }] },
    "…",
    { "date": "2026-12-05", "balance": -2406071, "dueItems": [] }
  ],
  "fixedBeforePayday": 1900000,
  "safeDailySpend": 0,
  "shortEvenIfNoSpending": 1627501,
  "spentToday": 0,
  "leftToday": 0,
  "overspentToday": 0,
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
| `brokeDate` | date hoặc `null` | Ngày số dư dự báo xuống dưới 0 lần đầu; `null` nếu đủ tới lương. Cùng giá trị `brokeDate` của tool `runway` |
| `shortfallAtPayday` | int | Số dư cuối ngày lương, trước khi nhận lương (đồng); âm là thiếu |
| `points` | list | Số dư dự báo cuối mỗi ngày, từ hôm nay (số dư hiện tại) tới hết ngày lương, cho biểu đồ. Mỗi phần tử: `date`, `balance` (đồng, âm là thiếu), `dueItems` (khoản cố định trừ trong ngày: `name`, `amount`). Có `daysToPayday + 1` phần tử |
| `fixedBeforePayday` | int | Tổng khoản cố định đến hạn từ ngày mai tới hết ngày lương (đồng) |
| `safeDailySpend` | int | Mỗi ngày tiêu tối đa bao nhiêu để không hết tiền trước lương: (`balance` − `fixedBeforePayday`) ÷ `daysToPayday`, làm tròn xuống (đồng). `0` nếu không đủ |
| `shortEvenIfNoSpending` | int | Không tiêu gì vẫn thiếu bao nhiêu tới lương (đồng); `0` nếu đủ |
| `spentToday` | int | Chi **không cố định** trong hôm nay (đồng). "Hôm nay" theo `DEMO_TODAY` nếu có, không thì ngày thật giờ Việt Nam. Khoản cố định không tính vì đã nằm ngoài mức tiêu mỗi ngày |
| `leftToday` | int | `safeDailySpend` − `spentToday`, nhỏ nhất là `0` (đồng) |
| `overspentToday` | int | Hôm nay tiêu vượt `safeDailySpend` bao nhiêu (đồng); `0` nếu chưa vượt. Giao diện hiện số này thay cho số âm |
| `asOf` | datetime | Thời điểm tính |

Giao diện gọi lại endpoint này sau mỗi lần thêm, sửa, xoá lời nhắc thành công, nên biểu đồ luôn khớp với câu trả lời của trợ lý.

## 3b. `GET /users/{userId}/reminders`: thẻ nhắc khi mở app (chỉ đọc)

Dùng cùng hàm với tool `recurring_expenses`, để thẻ nhắc và câu trả lời của AI luôn khớp nhau.

**Trả về `200`**

```json
{
  "userId": "minh",
  "asOf": "2026-11-25T09:30:00+07:00",
  "overdue": [
    { "recurId": "wifi", "name": "Wifi chia phòng", "dueDate": "2026-11-10", "amount": 100000 }
  ],
  "upcoming": [
    { "recurId": "fuel", "name": "Xăng xe", "dueDate": "2026-11-30", "amount": 100000 }
  ],
  "upcomingTotal": 100000
}
```

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `overdue` | list | Lời nhắc chưa trả (`REMIND` có `status = pending`) với `dueDate` trước hôm nay, cũ nhất trước |
| `upcoming` | list | Khoản cố định (`RECUR`) đến hạn từ hôm nay tới hết 7 ngày sau, theo ngày. Khoản đến hạn hôm nay chỉ có khi chưa trả; phần hôm nay chỉ có ở thẻ, `upcoming` của tool `recurring_expenses` vẫn tính từ ngày mai |
| `recurId`, `name`, `dueDate`, `amount` | string, string, date, int | Mỗi phần tử của `overdue` và `upcoming` có cùng dạng này. `amount` tính bằng đồng |
| `kind` | `"collect"`? | Chỉ có ở lời nhắc đòi tiền bạn bè. Không có trường này nghĩa là khoản phải trả |
| `upcomingTotal` | int | Tổng `amount` của các khoản **phải trả** trong `upcoming` (đồng), không tính `kind = "collect"`; giao diện không phải tự cộng |
| `asOf` | datetime | Thời điểm tính |

**Lỗi:** `404 USER_NOT_FOUND` như mục 4.

> Chưa có thao tác "đã trả" hay "hoãn". Endpoint này chỉ đọc; đánh dấu lời nhắc cần một tool mức `write`, để sau.

## 3c. Ghi lời nhắc: `POST`, `PATCH`, `DELETE`

Ba thao tác này ghi vào khoản cố định (`RECUR`) của đúng `userId` trên đường dẫn. `GET /reminders` (mục 3b), tool `recurring_expenses` và tool `runway` đọc cùng dữ liệu nên thấy thay đổi ngay. Chỉ API ghi được; tool của AI vẫn chỉ đọc (tool `split_bill` chỉ gợi ý qua `suggestedReminder` ở mục 2).

| Thao tác | Body | Trả về |
|---|---|---|
| `POST /users/{userId}/reminders` | `{ requestId, name, amount, dueDate, repeat?, kind? }` | `201` và `{ recurId, name, dueDate, amount, kind? }` |
| `PATCH /users/{userId}/reminders/{recurId}` | `{ requestId, name?, amount?, dueDate? }`, có ít nhất một trường cần sửa | `200` và `{ recurId, name, dueDate, amount }` |
| `DELETE /users/{userId}/reminders/{recurId}` | `{ requestId }` | `200` và `{ recurId }` |

Ví dụ body của `POST`:

```json
{ "requestId": "7f1c1f6e-3c58-4d0b-9a39-5a1b1c3d2e4f", "name": "Sinh nhật", "amount": 50000, "dueDate": "2026-11-28", "repeat": "none" }
```

| Trường | Quy tắc |
|---|---|
| `requestId` | UUID v4, bắt buộc ở cả ba thao tác |
| `name` | 1 đến 60 ký tự sau khi cắt khoảng trắng hai đầu, không có xuống dòng hay ký tự điều khiển. Chỉ là dữ liệu, không bao giờ là lệnh cho AI |
| `amount` | Số nguyên đồng, từ 1 đến 1.000.000.000 (không nhận chuỗi hay số thập phân) |
| `dueDate` | `YYYY-MM-DD`, từ hôm nay đến hết 5 năm tới (tính 366 ngày mỗi năm). Riêng `PATCH` được gửi lại ngày đang hiện trên thẻ, kể cả đã quá hạn; khi đó lịch giữ nguyên |
| `repeat` | Chỉ có ở `POST`: `"none"` (mặc định, trả một lần) hoặc `"monthly"` (hàng tháng, kể từ `dueDate`) |
| `kind` | Chỉ có ở `POST`: `"pay"` (mặc định, khoản phải trả) hoặc `"collect"` (đòi tiền bạn bè: hiện trên thẻ, không trừ khi dự báo). Không đổi được bằng `PATCH`. Phản hồi chỉ có `kind` khi là `"collect"` |

Trường lạ và trường có giá trị `null` đều bị từ chối.

**Lỗi** (dạng như mục 4)

| HTTP | `code` | Khi nào |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Sai quy tắc ở bảng trên |
| 404 | `USER_NOT_FOUND` | `userId` không phải tài khoản mẫu |
| 404 | `REMINDER_NOT_FOUND` | `recurId` không có, đã xoá, hoặc thuộc người khác |
| 409 | `REMINDER_LIMIT_REACHED` | `POST` khi đã có 50 khoản đang hoạt động (tính cả khoản có sẵn) |
| 429 | `RATE_LIMITED` | Quá 10 lần ghi mỗi phút hoặc 200 lần mỗi ngày. Đếm riêng với `POST /chat`, có header `Retry-After` |
| 500 | `INTERNAL` | Lỗi khác |

**Chống chạy trùng**
- Gửi lại cùng `requestId` trong 10 phút: trả đúng kết quả lần đầu, không ghi lần hai và không tính vào giới hạn tần suất. Body của lần gửi lại không được xét ngoài bước kiểm tra đầu vào.
- Phạm vi của `requestId` là một người dùng và một thao tác (với `PATCH` và `DELETE` thì thêm `recurId`). Lưu rồi xoá bằng cùng `requestId` vẫn chạy cả hai.
- Lần đầu còn đang xử lý: chờ rồi trả cùng kết quả, quá thời gian chờ thì `500 INTERNAL`. Lần đầu bị lỗi: gửi lại thì được xử lý lại.

## 3d. Thử thách tiết kiệm giữ chuỗi

Mỗi người có tối đa **một thử thách đang chạy**. Mặc định là **chuỗi không giới hạn** (kiểu chuỗi TikTok): giữ được bao nhiêu ngày thì chuỗi dài bấy nhiêu, lỡ một ngày (không cứu) thì chuỗi về 0 nhưng thử thách vẫn chạy, chỉ kết thúc khi bấm dừng. Có `targetDays` thì là thử thách có hạn. Mọi số liệu (chuỗi, tiền tiết kiệm, ngày còn lại) do backend tính; giao diện chỉ hiển thị, không tự cộng.

| Thao tác | Body | Trả về |
|---|---|---|
| `GET /users/{userId}/challenge` | – | `200 { challenge: Challenge \| null }`: thử thách mới nhất chưa bị dừng (đang chạy, đã hoàn thành hoặc đã kết thúc) |
| `GET /users/{userId}/challenge/suggestions` | – | `200 { items: [{ keyword, dailyAmount }] }`: 2 khoản người dùng hay chi (ăn uống, di chuyển, mua sắm, giải trí), tiền mỗi ngày do backend tính. Dùng cho bảng chọn khi bấm chip "Giữ chuỗi" |
| `POST /users/{userId}/challenge` | `{ requestId, keyword, targetDays?, dailyAmount? }` | `201 Challenge`. Bắt đầu từ hôm nay, có 1 lượt cứu chuỗi. `title` do backend ghép: "Không trà sữa" hoặc "7 ngày không trà sữa". Thiếu `dailyAmount` thì backend tính từ chi tiêu; không có dữ liệu thì `400 AMOUNT_NEEDED` |
| `POST /users/{userId}/challenge/checkin` | `{ requestId, result: "kept" \| "missed", rescue?: boolean, day?: "today" \| "yesterday" }` | `200 Challenge` kèm `message` (câu chúc ngắn theo giọng người dùng, không gọi AI) |
| `POST /users/{userId}/challenge/stop` | `{ requestId }` | `200 { challenge: null }` |

**`Challenge`**

```json
{
  "challengeId": "c-7f1c1f6e-…", "title": "7 ngày không trà sữa", "keyword": "trà sữa",
  "dailyAmount": 45000, "targetDays": 7, "startDate": "2026-11-25", "endDate": "2026-12-01",
  "phase": "running", "streak": 3, "bestStreak": 3, "heldDays": 3,
  "savedSoFar": 135000, "savedIfComplete": 315000, "daysLeft": 4,
  "todayStatus": "kept", "rescuesLeft": 0, "canRescueYesterday": false,
  "days": [{ "date": "2026-11-25", "result": "kept", "amount": 45000 }, "…"],
  "message": "Giữ chuỗi ngon lành! 🔥 3 ngày rồi đó"
}
```

| Trường | Ghi chú |
|---|---|
| `phase` | `running` (còn nhận ghi nhận), `completed` (giữ đủ mọi ngày), `ended` (đã qua ngày cuối mà chưa đủ). Chuỗi không giới hạn luôn là `running` tới khi dừng |
| `targetDays`, `endDate`, `savedIfComplete`, `daysLeft` | `null` với chuỗi không giới hạn |
| `streak` | Số ngày giữ được liên tiếp tính tới hôm nay; hôm nay chưa ghi nhận thì tính tới hôm qua |
| `savedSoFar` | Số ngày `kept` và `rescued` nhân `dailyAmount` (đồng). Ngày lỡ không cộng |
| `todayStatus` | `kept` (gồm cả được cứu), `missed`, `pending` (chưa ghi nhận) |
| `days[].result` | `kept`, `rescued`, `missed` (kể cả ngày đã qua mà quên ghi nhận), `pending` (hôm nay), `upcoming` |
| `canRescueYesterday` | `true` khi hôm qua quên ghi nhận và còn lượt cứu: giao diện hỏi "Dùng lượt cứu chuỗi không?" khi mở app |
| `message` | Chỉ có ở phản hồi `checkin` |

**Quy tắc**
- `targetDays` (nếu có) 3 đến 30; `dailyAmount` số nguyên đồng 1.000 đến 1.000.000; `keyword` 1 đến 40 ký tự, chỉ là dữ liệu.
- Mỗi ngày chỉ ghi nhận **một lần**; lần sau cùng ngày không đổi gì và trả lại trạng thái hiện tại.
- `result: "missed", rescue: true` dùng lượt cứu: ngày đó tính là `rescued`, chuỗi giữ nguyên, vẫn cộng tiền.
- `day: "yesterday"` chỉ dùng để cứu ngày hôm qua bị quên (phải kèm `result: "missed", rescue: true`), không cứu ngày cũ hơn.
- Giữ đủ mọi ngày thì thử thách chuyển sang `completed`; khi đó (hoặc khi `ended`, hoặc sau `stop`) mới tạo được thử thách mới.
- Chống chạy trùng bằng `requestId` như mục 3c, và dùng chung giới hạn tần suất ghi với lời nhắc.

| HTTP | `code` | Khi nào |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Sai quy tắc ở trên |
| 404 | `USER_NOT_FOUND` | `userId` không phải tài khoản mẫu |
| 404 | `CHALLENGE_NOT_FOUND` | `checkin` hoặc `stop` khi không có thử thách đang chạy |
| 409 | `CHALLENGE_ALREADY_ACTIVE` | `POST` khi đang có thử thách chạy |
| 400 | `AMOUNT_NEEDED` | Khoản tự nhập không có trong chi tiêu gần đây và không gửi `dailyAmount`: giao diện hỏi số tiền mỗi ngày rồi gửi lại |
| 409 | `NO_RESCUE_LEFT` | Muốn cứu chuỗi khi đã hết lượt, hoặc hôm qua không cứu được |
| 429 | `RATE_LIMITED` | Như mục 3c |

## 4. Lỗi

Mọi lỗi trả cùng một dạng. `message` viết bằng tiếng Việt, hiển thị thẳng cho người dùng được, và **không lộ chi tiết kỹ thuật**.

```json
{ "error": { "code": "RATE_LIMITED", "message": "Bạn nhắn hơi nhanh, đợi chút rồi thử lại nhé." } }
```

| HTTP | `code` | Khi nào |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Thiếu trường, sai kiểu, tin nhắn rỗng hoặc quá dài |
| 401 | `UNAUTHORIZED` | Thiếu token phiên, token sai hoặc hết hạn |
| 403 | `FORBIDDEN` | `userId` trong yêu cầu khác người của token |
| 404 | `USER_NOT_FOUND` | `POST /session` với `userId` không phải tài khoản mẫu |
| 404 | `CONVERSATION_NOT_FOUND` | `conversationId` không tồn tại. Giao diện sẽ bỏ mã cũ và gửi lại không có `conversationId` |
| 429 | `RATE_LIMITED` | Vượt giới hạn tần suất. Có header `Retry-After` (giây) |
| 500 | `INTERNAL` | Lỗi khác, kể cả lỗi khi gọi Bedrock |

**Giới hạn tần suất của `POST /chat` (`429 RATE_LIMITED`)**
- Mỗi người tối đa **10 tin mỗi phút** theo đồng hồ (09:30:00–09:30:59 là một phút) và **200 tin mỗi ngày** theo giờ Việt Nam (về 0 lúc 0h).
- Câu thông báo khác nhau cho từng trần:
  - Trần phút: "Bạn nhắn hơi nhanh, đợi chút rồi thử lại nhé." `Retry-After` là số giây tới đầu phút kế tiếp.
  - Trần ngày: "Hôm nay bạn đã nhắn đủ 200 tin rồi, mai mình trò chuyện tiếp nhé." `Retry-After` là số giây tới 0h hôm sau.
- Chỉ tính tin được xử lý thật. Gửi lại một `requestId` đã có kết quả không bị tính. Tin bị từ chối vì quá tần suất có thể gửi lại sau với cùng `requestId`.

**Gửi lại cùng `requestId`**
- Lần đầu đã xong: trả **đúng kết quả cũ**, không xử lý lần hai (mục 2).
- Lần đầu **còn đang xử lý**: backend chờ lần đầu xong rồi trả **cùng kết quả**, trong giới hạn thời gian chờ ở mục 1. Quá thời gian đó thì trả `500 INTERNAL`.
- Lần đầu bị lỗi: gửi lại cùng `requestId` thì được xử lý lại.

## 5. Giao diện xử lý thế nào

| Tình huống | Giao diện làm gì |
|---|---|
| `VITE_API_URL` trống | Dùng mock, hiện huy hiệu "Dữ liệu thử" |
| Không kết nối được: lỗi mạng, hết 30 giây, `404` không có body lỗi đúng dạng, `502`, `503`, `504` | Coi như backend chưa chạy: dùng mock, hiện huy hiệu "Dữ liệu thử" |
| Lỗi đúng dạng ở mục 4 | Hiện `message` trong bong bóng chat, **không** rơi về mock |
| `CONVERSATION_NOT_FOUND` | Bỏ `conversationId` cũ, tự gửi lại một lần không kèm mã |

## 6. Việc để sau (chưa thuộc hợp đồng này)

- Đăng nhập thật (ví dụ Cognito) thay cho `userId` gửi từ giao diện.
- Đánh dấu lời nhắc "đã trả" hoặc "hoãn" (thẻ nhắc chỉ đọc đã có ở mục 3b).
