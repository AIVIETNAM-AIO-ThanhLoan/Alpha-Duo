# Mô hình dữ liệu DynamoDB – Ví Bạn

> **File dùng chung.** Sửa phải báo bên kia. Cập nhật 28/11/2026: chốt múi giờ và script nạp dữ liệu mẫu (đã thống nhất với Nhã).
>
> **Nguồn chuẩn:** dữ liệu mẫu `scripts/seed-data.json`, sinh bởi `scripts/seed/generate.py`. Mọi thuộc tính dưới đây đều có trong file đó, trừ những chỗ ghi "chưa dùng trong dữ liệu mẫu".

## 1. Tổng quan

**Bảng**
- Một bảng duy nhất (single-table design) tên **`ViBan`**.
- Khoá chính: `PK` (partition key, string) + `SK` (sort key, string).
- Chế độ provisioned **5 RCU / 5 WCU**, chưa có GSI. Mức này nằm trong gói miễn phí vĩnh viễn của DynamoDB (25 RCU, 25 WCU, 25 GB).

**Cách tổ chức**
- Mọi bản ghi của một người dùng có chung `PK = USER#<userId>`. Loại bản ghi phân biệt bằng tiền tố của `SK`.
- Nhờ vậy một `Query` theo `PK` lấy được mọi dữ liệu của một người.
- Giao dịch, nhắc thanh toán, tin nhắn tự sắp theo thời gian, vì ngày giờ nằm ngay trong `SK`.
- Mỗi item có thêm `entityType`: `PROFILE`, `RECUR`, `REMIND`, `TX`, `CONV`, `MSG`.

**Quy ước**

| Loại | Quy ước |
|---|---|
| Tiền | Số nguyên **đồng**, luôn dương. Thu hay chi do `type` quyết định. Không dùng số thực |
| Thời điểm | ISO 8601 **giờ Việt Nam**: `2026-11-24T23:15:00+07:00`. Mọi bản ghi đều ghi `+07:00`, không ghi UTC (`Z`). Mọi thời điểm cùng múi nên so sánh chuỗi cũng là so sánh thời gian |
| Ngày | `YYYY-MM-DD`, ví dụ `2026-11-26` |
| "Hôm nay" | Backend tính theo múi giờ **`Asia/Ho_Chi_Minh`**, không theo giờ máy chủ (Lambda chạy UTC). Ví dụ 23:30 ngày 27/11 giờ Việt Nam vẫn là hôm nay 27/11, còn 00:30 ngày 28/11 là hôm nay 28/11. Dùng cho ngày lương kế tiếp, nhắc quá hạn, "tháng này" và cửa sổ 28 ngày |
| Danh mục | Mã tiếng Anh, xem mục 5 |
| Tài khoản mẫu | `userId` là `minh`, `lan`, `co-ha` |

**Không còn trong phạm vi** (đã bỏ so với bản trước): người nhận (`CONTACT#`), cảnh báo rủi ro (`ALERT#`), ảnh hoá đơn (`imageKey`), giao dịch chuyển khoản (`type = transfer`).

## 2. Các loại bản ghi

| Loại | PK | SK | Thuộc tính |
|---|---|---|---|
| Hồ sơ | `USER#<userId>` | `PROFILE` | displayName, age, occupation, balance, payday, monthlyIncome, isDemo, writingStyle, spendingHabits, recentMood, moodUpdatedAt |
| Khoản cố định | `USER#<userId>` | `RECUR#<recurId>` | recurId, name, amount, cycle, dueDay hoặc dueWeekday, category, active |
| Nhắc thanh toán | `USER#<userId>` | `REMIND#<dueDate>#<recurId>` | recurId, dueDate, amount, status |
| Giao dịch | `USER#<userId>` | `TX#<occurredAt>#<txId>` | txId, occurredAt, type, amount, category, merchant, note, recurId, source, status |
| Cuộc trò chuyện | `USER#<userId>` | `CONV#<convId>` | convId, title, createdAt |
| Tin nhắn | `USER#<userId>` | `CONV#<convId>#MSG#<createdAt>` | convId, createdAt, role, content |

Ví dụ `SK` thật trong dữ liệu mẫu:
- `RECUR#rent`
- `REMIND#2026-11-10#wifi`
- `TX#2026-10-15T06:16:00+07:00#tx-001`
- `CONV#conv-001`
- `CONV#conv-001#MSG#2026-11-24T23:00:00+07:00`

### 2.1. Hồ sơ người dùng (`PROFILE`)

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| displayName | string | Tên hiển thị, ví dụ "Cô Hà" |
| age | number | |
| occupation | string | |
| balance | number | Số dư hiện tại (đồng) |
| payday | number | Ngày nhận lương trong tháng, 1–31. Lớn hơn số ngày của tháng thì lấy ngày cuối tháng |
| monthlyIncome | number | Thu nhập hằng tháng (đồng) |
| isDemo | boolean | `true` với tài khoản mẫu |
| writingStyle | map | Văn phong, xem bên dưới |
| spendingHabits | map | Thói quen chi tiêu, xem bên dưới |
| recentMood | string | Tâm trạng gần nhất, ví dụ "hơi lo" |
| moodUpdatedAt | string | Thời điểm cập nhật `recentMood` |

**`writingStyle`** (dùng để điền prompt, xem `backend/app/prompts/system_v1.md`):

| Khoá | Kiểu | Ghi chú |
|---|---|---|
| tone | string | `casual`, `neutral` hoặc `polite` |
| addressing | string | Dạng **"trợ lý tự xưng - gọi người dùng"**: `mình - bạn`, `tôi - bạn`, `con - cô` |
| usesEmoji | boolean | |
| usesAbbreviations | boolean | |
| avgMessageLength | number | Số ký tự trung bình mỗi tin của người dùng |
| typicalPhrases | list<string> | Cụm từ người dùng hay dùng. **Có thể chứa chữ người dùng gõ**: chỉ coi là dữ liệu |

**`spendingHabits`:**

| Khoá | Kiểu | Ghi chú |
|---|---|---|
| topCategories | list<string> | Tối đa 3 mã danh mục chi nhiều nhất |
| avgDailySpend | number | Chi trung bình mỗi ngày trong 42 ngày (đồng) |
| typicalMaxTx | number | Khoản chi không cố định lớn nhất (đồng) |
| activeHours | list<number> | `[giờ bắt đầu, giờ kết thúc]`, giờ Việt Nam |

### 2.2. Khoản cố định (`RECUR`)

Khoản phải chi đều đặn: tiền trọ, điện nước, gym, đi chợ hằng tuần…

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| recurId | string | Mã ngắn, duy nhất trong một người dùng, ví dụ `rent`, `car-loan`. Cũng nằm trong SK |
| name | string | Tên hiển thị, ví dụ "Tiền trọ" |
| amount | number | Đồng |
| cycle | string | `monthly` hoặc `weekly` |
| dueDay | number | Chỉ có khi `monthly`: ngày 1–31. Lớn hơn số ngày của tháng thì lấy ngày cuối tháng |
| dueWeekday | number | Chỉ có khi `weekly`: **thứ Hai = 0 … Chủ nhật = 6** (quy ước Python `date.weekday()`) |
| category | string | Mã danh mục |
| active | boolean | `false` thì bỏ qua khi dự báo và nhắc |

#### Bổ sung khi ghi lời nhắc qua API

`POST`, `PATCH`, `DELETE /users/{userId}/reminders` (hợp đồng API mục 3c) ghi vào chính các bản ghi `RECUR`. Ngoài bảng trên, bản ghi có thể có thêm các giá trị và thuộc tính sau. Dữ liệu mẫu chưa dùng phần này, trừ `active = true`.

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| recurId | string | Bản ghi do `POST` tạo có mã `u-<requestId>` và `category = other` |
| cycle | string | Thêm giá trị `once`: trả một lần. `POST` có `repeat = none` tạo `once`, `repeat = monthly` tạo `monthly` |
| dueDate | string? | Ngày đến hạn `YYYY-MM-DD`. Bắt buộc khi `cycle = once`, khi đó không có `dueDay` và `dueWeekday` |
| startsOn | string? | `YYYY-MM-DD`, chỉ ghi cho `monthly` và `weekly`: kỳ trước ngày này không tính, `REMIND` quá hạn trước ngày này cũng bỏ qua. Ghi khi `POST` tạo khoản hàng tháng, hoặc khi `PATCH` dời sang ngày khác |
| active | boolean | `POST` ghi `true`, `DELETE` ghi `false`. Khi đọc, thiếu thuộc tính này được coi là `true` |
| deletedBy | string? | `requestId` của lần `DELETE` đã xoá. Nhờ vậy chạy lại đúng yêu cầu đó vẫn thành công, yêu cầu xoá khác nhận `404` |
| expiresAt | number? | Giây Unix, thuộc tính TTL của bảng: thời điểm xoá mềm cộng 30 ngày. Chỉ ghi khi xoá bản ghi có mã bắt đầu bằng `u-` |
| kind | string? | Chỉ ghi khi bằng `collect`: tiền bạn bè nợ người dùng (lời nhắc đòi tiền, ADR 0006). Thiếu thuộc tính này nghĩa là `pay` (khoản người dùng phải trả), nên bản ghi cũ giữ nguyên nghĩa. Khoản `collect` hiện trên thẻ nhắc nhưng **không** được trừ khi dự báo, không có trong tool `recurring_expenses` và không cộng vào `upcomingTotal` |

- **Xoá là xoá mềm** (`active = false`, kèm `expiresAt` nếu mã bắt đầu bằng `u-`), không xoá vật lý ngay: API không gọi `DeleteItem`, DynamoDB tự dọn sau khi `expiresAt` qua. Bản ghi khác (ví dụ dữ liệu mẫu) không có `expiresAt` và được giữ lại, vì nếu mất bản ghi thì `REMIND` quá hạn của nó sẽ hiện lại.
- **Không ghi đè nhầm:** tạo dùng điều kiện `attribute_not_exists(SK)`. Sửa dùng điều kiện bản ghi tồn tại và còn hoạt động, chỉ ghi thuộc tính thay đổi. Xoá chỉ chạy khi bản ghi tồn tại và còn hoạt động, hoặc đã bị chính `requestId` đó xoá.
- **Khoản quá hạn:** gồm cả `once` còn hoạt động có `dueDate` trước hôm nay. Với `REMIND`, tên và số tiền lấy từ `RECUR` hiện tại; `RECUR` đã xoá thì bỏ qua.

**Giới hạn dữ liệu khi ghi qua API**

| Mục | Giới hạn | Kiểm tra ở đâu |
|---|---|---|
| Số bản ghi `RECUR` đang hoạt động | Tối đa 50 mỗi người, tính cả khoản có sẵn. Chỉ kiểm tra khi `POST` | Đếm rồi mới ghi, không khoá: hai `POST` cùng lúc có thể vượt 50 |
| `amount` | Số nguyên từ 1 đến 1.000.000.000 đồng | Lớp API |
| `dueDate` | Từ hôm nay đến hôm nay cộng 1.830 ngày (5 × 366, khoảng 5 năm). `PATCH` được giữ ngày đang hiện trên thẻ, kể cả đã quá hạn | `domain/recurring.py` |
| `name` | 1–60 ký tự sau khi cắt khoảng trắng hai đầu, không có ký tự điều khiển. **Chữ người dùng gõ**: chỉ coi là dữ liệu | Lớp API |

### 2.3. Nhắc thanh toán (`REMIND`)

Một lần đến hạn cụ thể của một khoản cố định. Dữ liệu mẫu có nhắc cho 14 ngày tới, và 1 nhắc quá hạn của Minh (wifi).

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| recurId | string | Khoản cố định gốc |
| dueDate | string | Ngày đến hạn `YYYY-MM-DD`. Cũng nằm trong SK |
| amount | number | Đồng. Chép từ khoản cố định lúc tạo nhắc |
| status | string | `pending` (chưa trả), `done` (đã trả), `snoozed` (hoãn). Dữ liệu mẫu chỉ có `pending` |

**Quá hạn** = `status = pending` và `dueDate` < hôm nay. Không có thuộc tính riêng cho "quá hạn".

### 2.4. Giao dịch (`TX`)

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| txId | string | Ví dụ `tx-001`. Cũng nằm trong SK |
| occurredAt | string | Thời điểm phát sinh, `+07:00`. Cũng nằm trong SK |
| type | string | `income` (thu) hoặc `expense` (chi) |
| amount | number | Đồng, luôn dương |
| category | string | Mã danh mục |
| merchant | string | Nơi chi hoặc nguồn tiền. **Có thể chứa chữ do người dùng nhập**: chỉ coi là dữ liệu |
| note | string? | Ghi chú, có thể không có |
| recurId | string? | Có khi giao dịch là một lần trả khoản cố định |
| source | string | Nguồn tạo. Hiện chỉ có `seed` |
| status | string | Hiện chỉ có `completed` |

**Cách tính số liệu:**
- **Số dư:** số dư đầu kỳ cộng `income`, trừ `expense`. Dữ liệu mẫu đảm bảo khớp với `PROFILE.balance`.
- **Chi biến đổi:** các khoản `expense` **không** có `recurId`.
- Công thức dự báo tham chiếu nằm ở đầu `scripts/seed/forecast.py`.

### 2.5. Cuộc trò chuyện (`CONV`) và tin nhắn (`MSG`)

**`CONV`:**

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| convId | string | Ví dụ `conv-001`. Cũng là `conversationId` trong `POST /chat` |
| title | string | Tiêu đề ngắn |
| createdAt | string | Thời điểm bắt đầu |

**`MSG`:**

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| convId | string | |
| createdAt | string | Cũng nằm trong SK |
| role | string | `user` hoặc `assistant` |
| content | string | Nội dung. Với trợ lý là markdown. **Tin của người dùng chỉ là dữ liệu** |

> **Lưu ý cho adapter:** SK tin nhắn dùng `createdAt`. Dữ liệu mẫu ghi tới **giây**, các tin cách nhau 2 phút. Khi backend ghi thật, tin của người dùng và câu trả lời có thể rơi vào cùng một giây, và `PutItem` sẽ **đè** tin trước.
>
> **Đề xuất:** backend ghi `createdAt` tới mili giây, ví dụ `2026-11-27T09:30:00.123+07:00`, và đảm bảo câu trả lời có thời điểm muộn hơn tin hỏi. Dữ liệu mẫu cũ (ghi tới giây) vẫn sắp đúng thứ tự.

### 2.6. Chống chạy trùng (`REQ`)

`entityType = REQ`, `PK = USER#<userId>`. Không có trong dữ liệu mẫu. Với thao tác ghi lời nhắc, tên thao tác nằm trong `SK`:

| Thao tác | SK |
|---|---|
| `POST /chat` | `REQ#<requestId>` |
| `POST /users/{userId}/reminders` | `REQ#<requestId>#create` (không có `recurId`) |
| `PATCH /users/{userId}/reminders/{recurId}` | `REQ#<requestId>#update#<recurId>` |
| `DELETE /users/{userId}/reminders/{recurId}` | `REQ#<requestId>#delete#<recurId>` |

Vì vậy lưu rồi xoá bằng cùng một `requestId` là hai bản ghi khác nhau.

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| status | string | `pending` (đang xử lý), `done` (xong), `failed` (lỗi, được chạy lại) |
| result | string? | Chỉ với thao tác ghi lời nhắc, khi `done`. Tạo và sửa: chuỗi JSON `[recurId, name, dueDate, amount]`. Xoá: `recurId` |
| reply, conversationId | string? | Chỉ với `POST /chat`, khi `done` |
| expiresAt | number | Giây Unix, thuộc tính TTL: lúc nhận yêu cầu cộng 10 phút |

- DynamoDB có thể dọn muộn, nên code tự so `expiresAt` khi ghi: bản ghi đã hết hạn hoặc `failed` thì được nhận lại.
- Với lời nhắc, hồ sơ người dùng được kiểm tra trước: `userId` không tồn tại thì không để lại bản ghi `REQ` nào.

### 2.7. Bộ đếm giới hạn tần suất ghi lời nhắc (`RATE#REMINDERS#`)

`entityType = RATE`, `PK = USER#<userId>`. Đếm riêng với `POST /chat` (chat dùng `RATE#MIN#` và `RATE#DAY#`). `POST`, `PATCH`, `DELETE` lời nhắc dùng chung một bộ đếm. Cửa sổ cố định theo đồng hồ giờ Việt Nam.

| Cửa sổ | SK | Giới hạn | `expiresAt` (giây Unix, TTL) |
|---|---|---|---|
| Phút | `RATE#REMINDERS#MIN#<YYYY-MM-DDTHH:MM>` | 10 lần | Đầu phút kế tiếp cộng 1 phút |
| Ngày | `RATE#REMINDERS#DAY#<YYYY-MM-DD>` | 200 lần | 0h hôm sau cộng 1 ngày |

- Thuộc tính: `hits` (số lần đã tính) và `expiresAt`. Tăng bằng một `UpdateItem` có điều kiện `hits` chưa tới giới hạn, nên yêu cầu bị từ chối không làm tăng bộ đếm đã đầy.
- Kiểm tra phút trước, ngày sau: bị từ chối vì trần phút thì không trừ vào trần ngày.
- TTL chỉ để dọn bản ghi cũ. Giới hạn tự mới lại vì khoá của phút hoặc ngày kế tiếp khác đi, không phụ thuộc lúc DynamoDB dọn.
- Gửi lại một `requestId` đã có kết quả không bị đếm. Yêu cầu đã qua bước kiểm tra đầu vào rồi mới lỗi (ví dụ `404 REMINDER_NOT_FOUND`, quá 50 khoản, ngày trước hôm nay) vẫn bị đếm. `404 USER_NOT_FOUND` thì không.
- Ngày và phút ở đây theo giờ thật, không theo `DEMO_TODAY`.

### 2.8. Thử thách tiết kiệm (`CHALLENGE`)

Hai loại bản ghi, cùng tiền tố `CHALLENGE#` nên một truy vấn đọc được cả thử thách và các ngày của nó.

| Bản ghi | SK | Thuộc tính |
|---|---|---|
| Thử thách | `CHALLENGE#<challengeId>` | `entityType = CHALLENGE`, challengeId (`c-<requestId>`), title, keyword (chữ người dùng chọn, chỉ là dữ liệu), dailyAmount (đồng), targetDays (3–30, không có với chuỗi không giới hạn), startDate (`YYYY-MM-DD`), status (`active` \| `completed` \| `stopped`), rescuesLeft (mặc định 1), rescuedDays (tập ngày đã cứu, để cứu lại cùng ngày không trừ lượt lần hai), createdAt |
| Ngày ghi nhận | `CHALLENGE#<challengeId>#DAY#<YYYY-MM-DD>` | `entityType = CHALLENGE_DAY`, challengeId, day, result (`kept` \| `missed` \| `rescued`), requestId, createdAt |

- Mỗi ngày chỉ có một bản ghi (`attribute_not_exists(SK)`); ngày đã qua mà không có bản ghi được tính là lỡ.
- Chỉ API ghi; tool `savings_challenge` chỉ đọc qua `FinanceReader.latest_challenge()`.
- Dừng thử thách là đổi `status = stopped`, không xoá bản ghi.

### 2.9. Phiên (`SESSION`)

Một bản ghi cho mỗi token phiên (ADR 0007). Nằm ngoài phân vùng `USER#` vì token được tra trước khi biết người dùng.

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| PK | string | `SESSION#<sha256 của token>`. **Không lưu token gốc** |
| SK | string | `SESSION` |
| entityType | string | `SESSION` |
| userId | string | Tài khoản mẫu của phiên |
| createdAt | string | ISO 8601 |
| expiresAt | number | Giây Unix, lúc tạo cộng 12 giờ. TTL của bảng tự xoá; code vẫn tự kiểm tra hạn vì TTL xoá trễ |

Bộ đếm tần suất của `POST /session` là `RATE#SESSIONS#…` trong `USER#<userId>`.

## 3. Các truy vấn chính

Tất cả đều là `Query` theo `PK`, không cần `Scan` hay GSI.

| Mục đích | Điều kiện khoá | Ghi chú |
|---|---|---|
| Lấy hồ sơ | `PK = USER#<id>` AND `SK = PROFILE` | Hoặc `GetItem` |
| Danh sách khoản cố định | `PK = USER#<id>` AND `begins_with(SK, "RECUR#")` | Lọc `active = true` trong code |
| Nhắc trong khoảng ngày | `PK = USER#<id>` AND `SK BETWEEN "REMIND#<từ>" AND "REMIND#<đến>~"` | Ví dụ 7 ngày tới |
| Nhắc quá hạn | `PK = USER#<id>` AND `SK BETWEEN "REMIND#" AND "REMIND#<hôm nay>"` | Lấy đúng các nhắc có `dueDate` < hôm nay (SK của hôm nay dài hơn cận trên nên bị loại). Lọc `status = pending` trong code |
| Giao dịch trong khoảng thời gian | `PK = USER#<id>` AND `SK BETWEEN "TX#<từ>" AND "TX#<đến>~"` | Ví dụ 28 ngày gần nhất cho `dailyVariable` |
| Lịch sử một cuộc chat | `PK = USER#<id>` AND `begins_with(SK, "CONV#<convId>#MSG#")` | Không lấy bản ghi `CONV#<convId>` |
| Thông tin cuộc chat | `PK = USER#<id>` AND `SK = CONV#<convId>` | `GetItem` |

**Vì sao cận trên có thêm `~`:** SK còn đuôi `#<txId>` hoặc `#<recurId>`. Nếu chỉ dùng `"TX#<đến>"` làm cận trên thì sẽ sót các giao dịch có thời điểm đúng bằng `<đến>`. Ký tự `~` đứng sau mọi chữ, số và `#`, `-`, `+`, `:`, `.` theo thứ tự byte, nên nối thêm `~` là đủ.

**Mới nhất trước:** dùng `ScanIndexForward=False`, ví dụ để lấy 20 tin gần nhất của cuộc chat.

Ví dụ với `boto3` (Python, chỉ để tham khảo cho adapter):

```python
from boto3.dynamodb.conditions import Key

# Giao dịch 28 ngày gần nhất của Minh (hôm nay 2026-11-27)
table.query(
    KeyConditionExpression=Key("PK").eq("USER#minh")
    & Key("SK").between("TX#2026-10-30", "TX#2026-11-26~"),
)

# Lịch sử cuộc chat, cũ → mới
table.query(
    KeyConditionExpression=Key("PK").eq("USER#minh")
    & Key("SK").begins_with("CONV#conv-001#MSG#"),
)
```

Theo `CLAUDE.md`, hàm `async` không gọi `boto3` trực tiếp: phải bọc bằng `asyncio.to_thread`.

## 4. Ai đọc, ai ghi

Quyền DynamoDB tối thiểu cho từng tool (quy tắc an toàn số 3 trong `CLAUDE.md`):

| Thành phần | Đọc | Ghi |
|---|---|---|
| `runway` | PROFILE, RECUR, TX | – |
| `recurring_expenses` | RECUR, REMIND | – |
| `split_bill` | – (chỉ tính từ số người dùng nói, gợi ý lời nhắc qua `/chat`) | – |
| `savings_challenge` | TX (`note`, `merchant` để gợi ý khoản), CHALLENGE | – (chỉ soạn bản nháp qua `/chat`) |
| API thử thách | PROFILE, CHALLENGE | CHALLENGE, REQ, RATE |
| `reminders` (giai đoạn 2) | RECUR, REMIND | REMIND (`status`) |
| `profile` (giai đoạn 2) | PROFILE, MSG | PROFILE (`writingStyle`, `spendingHabits`, `recentMood`) |
| Lớp API (`/chat`) | PROFILE (điền prompt), CONV, MSG | CONV, MSG |
| `GET /summary` | PROFILE, RECUR, TX | – |

## 5. Danh mục chi tiêu

Danh mục là **hằng số trong code**, không lưu trong bảng. Danh sách giống nhau ở:
- `scripts/seed/personas.py` (`CATEGORY_IDS`)
- `src/data/categories.ts` (kèm tên và icon)

| Mã | Tên | Icon |
|---|---|---|
| food | Ăn uống | 🍜 |
| transport | Di chuyển | 🛵 |
| shopping | Mua sắm | 🛍️ |
| bills | Hoá đơn | 🧾 |
| entertainment | Giải trí | 🎬 |
| health | Sức khoẻ | 💊 |
| family | Gia đình | 👨‍👩‍👧 |
| income | Thu nhập | 💰 |
| other | Khác | 📦 |

## 6. Tạo bảng và nạp dữ liệu mẫu

**Tạo bảng** bằng AWS CLI. Thường tạo qua `template.yaml` (SAM) thì sẽ tương đương:

```bash
aws dynamodb create-table \
  --table-name ViBan \
  --attribute-definitions AttributeName=PK,AttributeType=S AttributeName=SK,AttributeType=S \
  --key-schema AttributeName=PK,KeyType=HASH AttributeName=SK,KeyType=RANGE \
  --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5
```

**Dữ liệu mẫu**
- `scripts/seed-data.json` là **danh sách item JSON thường**, không phải dạng có kiểu của DynamoDB. Mỗi item đã có `PK`, `SK`, `entityType`.
- Có 177 item cho 3 tài khoản.
- **Script nạp:** `backend/tools/load_seed.py` (Nhã viết). Script **chỉ đọc** `scripts/seed-data.json` rồi ghi vào bảng bằng `table.batch_writer()` của `boto3`. Script không tự sinh hay sửa dữ liệu.
- Ngày tháng tính lùi từ ngày chạy bộ sinh. Trước khi nạp nên sinh lại theo ngày hiện tại (giờ Việt Nam), rồi mới chạy script nạp:

```bash
.venv/bin/python -m scripts.seed --today 2026-11-28
```

- Hồ sơ, kịch bản và đáp án của từng người: `docs/sample-personas.md`.

## 7. Để sau (chưa làm)

- **Bản ghi chống chạy trùng `requestId`** của `POST /chat` (hợp đồng API giữ 10 phút). Ví dụ `SK = REQ#<requestId>`, kèm thuộc tính TTL. Nhã quyết khi làm lớp an toàn.
- **TTL cho tin nhắn cũ.**
- **Cập nhật `balance` an toàn khi có tool ghi giao dịch:** dùng `TransactWriteItems`. Hiện chưa có tool nào ghi giao dịch.
