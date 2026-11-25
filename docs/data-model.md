# Mô hình dữ liệu DynamoDB – Ví Bạn

> Giai đoạn hiện tại **chỉ là thiết kế**: ứng dụng chưa kết nối DynamoDB. Giao diện dùng dữ liệu mẫu sinh trong `src/data/personas.ts`, có cùng cấu trúc với mô hình dưới đây.

## 1. Tổng quan

- **Một bảng duy nhất** (single-table design) tên **`ViBan`**.
- Khoá chính gồm:
  - `PK` (partition key, string)
  - `SK` (sort key, string)
- Mọi bản ghi của một người dùng có **chung `PK = USER#<userId>`**. Loại bản ghi được phân biệt bằng **tiền tố của `SK`**. Nhờ vậy:
  - Một truy vấn `Query` lấy được mọi dữ liệu của một người.
  - Giao dịch, tin nhắn và cảnh báo tự sắp xếp theo thời gian, vì thời gian ISO nằm ngay trong `SK`.
- **Chế độ provisioned capacity: 5 RCU / 5 WCU**, chưa có GSI. Mức này nằm trong gói miễn phí vĩnh viễn của DynamoDB (25 RCU, 25 WCU, 25 GB lưu trữ mỗi tài khoản AWS).
- Mỗi item có thêm thuộc tính `entityType` (`PROFILE`, `TX`, `CONTACT`, `MSG`, `ALERT`) để dễ lọc khi xem dữ liệu hoặc xuất báo cáo.

**Quy ước chung**

- **Tiền:** số nguyên, đơn vị **đồng**, luôn dương. Tiền vào hay ra do `type` quyết định.
- **Thời gian:** chuỗi ISO 8601 UTC, ví dụ `2026-11-20T03:15:00.000Z`. Chuỗi ISO cùng định dạng sắp xếp theo chữ cái cũng là theo thời gian.
- **Ảnh:** lưu trên **S3**. DynamoDB chỉ lưu `imageKey`.

Kiểu TypeScript nằm ở `src/types/models.ts`. Hàm tạo khoá nằm ở `src/types/keys.ts`.

## 2. Các loại bản ghi

| Loại bản ghi | PK | SK | Thuộc tính chính |
|---|---|---|---|
| Hồ sơ người dùng | `USER#<userId>` | `PROFILE` | displayName, age, occupation, balance, payday, monthlyIncome, isDemo, writingStyle (map), spendingHabits (map), recentMood, moodUpdatedAt |
| Giao dịch | `USER#<userId>` | `TX#<occurredAt ISO>#<txId>` | type, amount, category, contactId, merchant, note, source, status |
| Người nhận | `USER#<userId>` | `CONTACT#<contactId>` | name, accountNumber, bankName, relation, isTrusted |
| Tin nhắn | `USER#<userId>` | `CONV#<convId>#MSG#<createdAt ISO>` | role, content, imageKey, detectedMood |
| Cảnh báo rủi ro | `USER#<userId>` | `ALERT#<createdAt ISO>#<alertId>` | txId, riskScore, reasons, action, userResponse, styleMatch |

### 2.1. Hồ sơ người dùng (`UserProfile`)

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| displayName | string | Tên hiển thị |
| age | number | |
| occupation | string | Nghề nghiệp |
| balance | number | Số dư hiện tại (đồng) |
| payday | number | Ngày nhận lương/trợ cấp trong tháng (1–31) |
| monthlyIncome | number | Thu nhập hằng tháng (đồng) |
| isDemo | boolean | `true` với tài khoản mẫu |
| writingStyle | map | Văn phong nhắn tin: `tone` (casual/neutral/polite), `addressing` (cách xưng hô, dạng "trợ lý tự xưng - gọi người dùng", ví dụ "con - cô"), `usesEmoji`, `usesAbbreviations`, `avgMessageLength`, `typicalPhrases` |
| spendingHabits | map | Thói quen chi tiêu: `topCategories`, `avgDailySpend`, `typicalMaxTx`, `activeHours` [giờ bắt đầu, giờ kết thúc] |
| recentMood | string | Tâm trạng gần nhất, ví dụ "vui", "lo lắng" |
| moodUpdatedAt | string (ISO) | |

`writingStyle` và `spendingHabits` là **nền để so sánh** cho tính năng phát hiện rủi ro sau này:
- Tin nhắn không giống văn phong thường ngày thì điểm `styleMatch` thấp.
- Giao dịch lệch khỏi thói quen chi tiêu thì điểm `riskScore` cao.

### 2.2. Giao dịch (`Transaction`)

| Thuộc tính | Kiểu | Giá trị |
|---|---|---|
| txId | string | Cũng nằm trong SK |
| occurredAt | string (ISO) | Cũng nằm trong SK |
| type | string | `income` (thu), `expense` (chi), `transfer` (chuyển khoản đi) |
| amount | number | Đồng, luôn dương |
| category | string | Mã danh mục, xem mục 4 |
| contactId | string? | Người nhận/người gửi, nếu có |
| merchant | string? | Nơi mua hàng hoặc nguồn tiền |
| note | string? | Ghi chú |
| source | string | `chat` (ghi qua chat), `receipt` (đọc hoá đơn), `transfer_screen` (màn hình chuyển tiền), `seed` (dữ liệu mẫu) |
| status | string | `completed`, `pending_review` (chờ xem lại), `held` (đang tạm giữ vì nghi rủi ro), `cancelled` |

**Cách tính số liệu:**
- **Số dư** chỉ tính giao dịch `completed`: cộng `income`, trừ `expense` và `transfer`.
- **"Đã chi"** là tổng `expense` + `transfer` đã `completed`.
- Giao dịch `held` hoặc `pending_review` chưa làm thay đổi số dư.

Các hàm tính nằm trong `src/utils/finance.ts`.

### 2.3. Người nhận (`Contact`)

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| contactId | string | Cũng nằm trong SK |
| name | string | |
| accountNumber | string | |
| bankName | string | |
| relation | string | Quan hệ: "mẹ", "chủ nhà", "đồng nghiệp", … |
| isTrusted | boolean | Người nhận quen. Chuyển cho người lạ là một dấu hiệu rủi ro |

### 2.4. Tin nhắn (`MessageRecord`)

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| convId | string | Mã cuộc trò chuyện, cũng nằm trong SK |
| createdAt | string (ISO) | Cũng nằm trong SK |
| role | string | `user` hoặc `assistant` |
| content | string | Nội dung, với trợ lý là markdown |
| imageKey | string? | Key ảnh trên S3 |
| detectedMood | string? | Tâm trạng nhận ra từ tin nhắn của người dùng |

### 2.5. Cảnh báo rủi ro (`RiskAlert`)

| Thuộc tính | Kiểu | Ghi chú |
|---|---|---|
| alertId | string | Cũng nằm trong SK |
| createdAt | string (ISO) | Cũng nằm trong SK |
| txId | string | Giao dịch bị đánh giá |
| riskScore | number | 0–100, càng cao càng rủi ro |
| reasons | list<string> | Ví dụ: "Người nhận mới", "Số tiền gấp 20 lần bình thường" |
| action | string | `allowed` (cho qua), `asked` (đã hỏi lại người dùng), `held` (tạm giữ), `cancelled` (đã huỷ) |
| userResponse | string? | Câu trả lời của người dùng khi được hỏi lại |
| styleMatch | number | 0–100, mức giống văn phong thường ngày |

## 3. Các truy vấn chính

Tất cả đều là `Query` trên `PK`, không cần `Scan` hay GSI.

| Mục đích | Điều kiện khoá | Hàm trong `keys.ts` |
|---|---|---|
| Lấy hồ sơ | `PK = USER#<id>` AND `SK = PROFILE` (hoặc `GetItem`) | `userPK`, `profileSK` |
| Giao dịch trong khoảng thời gian | `PK = USER#<id>` AND `SK BETWEEN TX#<từ> AND TX#<đến>` | `txRange(từ, đến)` |
| Lịch sử một cuộc chat | `PK = USER#<id>` AND `begins_with(SK, CONV#<convId>#)` | `convPrefix(convId)` |
| Danh sách cảnh báo | `PK = USER#<id>` AND `begins_with(SK, ALERT#)` | `SK_PREFIX.ALERT` |
| Danh sách người nhận | `PK = USER#<id>` AND `begins_with(SK, CONTACT#)` | `SK_PREFIX.CONTACT` |

**Lưu ý khi lọc giao dịch theo khoảng thời gian:** SK có hậu tố `#<txId>`, nên chuỗi `TX#<đến>` đứng trước mọi giao dịch có `occurredAt` đúng bằng `<đến>`. Hàm `txRange` thêm ký tự `￿` vào cận trên để không bỏ sót các giao dịch này.

**Mới nhất trước:** thêm `ScanIndexForward: false`. Ví dụ: lấy 20 giao dịch gần nhất, hoặc 50 tin nhắn cuối của cuộc chat.

Ví dụ với AWS SDK v3 (`@aws-sdk/lib-dynamodb`), để tham khảo cho backend sau này:

```ts
import { QueryCommand } from '@aws-sdk/lib-dynamodb';
import { TABLE_NAME, txRange, userPK } from '../src/types/keys';

// Giao dịch tháng 11/2026
const { from, to } = txRange('2026-11-01T00:00:00.000Z', '2026-11-30T23:59:59.999Z');
await doc.send(
  new QueryCommand({
    TableName: TABLE_NAME,
    KeyConditionExpression: 'PK = :pk AND SK BETWEEN :from AND :to',
    ExpressionAttributeValues: { ':pk': userPK('demo-minh'), ':from': from, ':to': to },
  }),
);

// Lịch sử cuộc chat, cũ → mới
await doc.send(
  new QueryCommand({
    TableName: TABLE_NAME,
    KeyConditionExpression: 'PK = :pk AND begins_with(SK, :prefix)',
    ExpressionAttributeValues: { ':pk': userPK('demo-minh'), ':prefix': 'CONV#c1#' },
  }),
);
```

## 4. Danh mục chi tiêu

Danh mục là **hằng số trong code** (`src/data/categories.ts`), không lưu trong bảng. Giao dịch chỉ lưu mã danh mục.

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

## 5. Tạo bảng và dữ liệu mẫu

Tạo bảng bằng AWS CLI:

```bash
aws dynamodb create-table \
  --table-name ViBan \
  --attribute-definitions AttributeName=PK,AttributeType=S AttributeName=SK,AttributeType=S \
  --key-schema AttributeName=PK,KeyType=HASH AttributeName=SK,KeyType=RANGE \
  --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5
```

**Dữ liệu mẫu:** `scripts/seed-data.json` chứa 3 tài khoản demo:

| userId | Người dùng |
|---|---|
| `demo-minh` | Minh, 20 tuổi, sinh viên |
| `demo-lan` | Lan, 30 tuổi, nhân viên văn phòng |
| `demo-ha` | Cô Hà, 55 tuổi |

- Mỗi tài khoản có 1 hồ sơ, 3 người nhận (ít nhất 1 người tin cậy) và khoảng 30 giao dịch trong 6 tuần.
- Mỗi phần tử trong `items` là một item hoàn chỉnh (có `PK`, `SK`, `entityType`), ở dạng JSON thường. Có thể nạp bằng `BatchWriteCommand` của `DynamoDBDocumentClient`, tối đa 25 item mỗi lần.
- Dữ liệu có một vài tình huống sẵn để thử tính năng cảnh báo sau này:
  - Minh có một giao dịch `pending_review` chuyển cho shop online lạ.
  - Cô Hà có một giao dịch `held` 15 triệu chuyển cho người lạ tự xưng nhân viên ngân hàng.

**Tạo lại file seed:** ngày tháng trong dữ liệu mẫu tính lùi từ hôm nay. Để tạo lại file seed theo ngày hiện tại:

```bash
npm run seed:export
```

Dữ liệu sinh từ cùng nguồn với giao diện (`src/data/personas.ts`) và có seed cố định. Vì vậy chạy trong cùng một ngày sẽ ra đúng số liệu giao diện đang hiển thị.

## 6. Hướng mở rộng (chưa làm)

- **GSI theo `contactId`:** tìm mọi giao dịch với một người nhận.
- **TTL cho tin nhắn cũ:** tự xoá tin nhắn quá hạn để tiết kiệm dung lượng.
- **Cập nhật `balance` an toàn khi ghi giao dịch:** dùng `TransactWriteItems` để ghi giao dịch và cập nhật số dư trong cùng một thao tác.
