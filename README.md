# Ví Bạn – Trợ lý tài chính cá nhân (giao diện)

Giao diện web app chatbot trợ lý tài chính cá nhân, dạng điện thoại. **Giai đoạn này chỉ có frontend tĩnh**: chưa gọi AI, chưa kết nối database. Trợ lý trả lời bằng câu trả lời giả lập (mock), dựa trên dữ liệu giao dịch mẫu.

Công nghệ: Vite + React + TypeScript + Tailwind CSS. Deploy trên **AWS Amplify Hosting**. Mô hình dữ liệu đã thiết kế sẵn cho **Amazon DynamoDB** (xem [docs/data-model.md](docs/data-model.md)).

## Chạy thử

Cần Node.js 18 trở lên.

```bash
npm install
npm run dev
```

Mở địa chỉ hiện trong terminal (thường là http://localhost:5173). Để xem dạng điện thoại trên máy tính: mở DevTools → bật chế độ thiết bị di động (Ctrl/Cmd + Shift + M).

Muốn thử trên điện thoại thật cùng mạng Wi-Fi: `npm run dev -- --host` rồi mở địa chỉ `Network` trên điện thoại.

## Build

```bash
npm run build     # kết quả nằm trong thư mục dist/
npm run preview   # xem thử bản build
```

## Biến môi trường

Sao chép `.env.example` thành `.env.local` (file này không được đưa lên git):

| Biến | Ý nghĩa |
|---|---|
| `VITE_API_URL` | Địa chỉ API backend, không có `/` ở cuối. **Để trống thì trợ lý trả lời mock.** Có giá trị thì app gọi `POST ${VITE_API_URL}/chat`. |

Vite đưa biến môi trường vào code **lúc build**. Vì vậy sau khi đổi biến, phải chạy lại `npm run dev`, hoặc build lại trên Amplify.

## Deploy lên AWS Amplify Hosting

File `amplify.yml` ở thư mục gốc đã khai báo sẵn cách build: chạy `npm ci`, rồi `npm run build`, kết quả lấy từ thư mục `dist`.

1. **Đưa code lên GitHub.** Push nhánh muốn deploy, ví dụ `main`.
2. **Tạo app Amplify.**
   1. Đăng nhập AWS Console, mở dịch vụ **AWS Amplify**.
   2. Chọn **Create new app**, chọn nguồn **GitHub**, bấm **Next**.
   3. Cho phép Amplify truy cập GitHub, rồi chọn **repository** và **nhánh** (`main`).
3. **Kiểm tra cấu hình build.** Amplify tự nhận file `amplify.yml`. Trong phần build settings cần thấy:
   - `npm ci` và `npm run build`
   - `baseDirectory: dist`
4. **(Tuỳ chọn) Biến môi trường.** Mở **Advanced settings → Environment variables** và thêm `VITE_API_URL`. Bỏ qua bước này để dùng mock.
5. **Deploy.** Bấm **Save and deploy**, đợi các bước Provision → Build → Deploy chạy xong. App sẽ có địa chỉ dạng `https://main.xxxxxxxx.amplifyapp.com`.
6. **Thêm rewrite rule cho ứng dụng một trang (SPA).** Rule này trả về `/index.html` với mọi đường dẫn không phải file tĩnh, để mở thẳng hoặc tải lại một đường dẫn bất kỳ không bị lỗi 404.
   1. Vào **Hosting → Rewrites and redirects → Manage redirects**.
   2. Thêm rule sau:

      | Source address | Target address | Type |
      |---|---|---|
      | `</^[^.]+$\|\.(?!(css\|gif\|ico\|jpg\|jpeg\|js\|png\|txt\|svg\|webp\|woff\|woff2\|ttf\|map\|json)$)([^.]+$)/>` | `/index.html` | `200 (Rewrite)` |

   3. Hoặc chọn **Open text editor** rồi dán:

      ```json
      [
        {
          "source": "</^[^.]+$|\\.(?!(css|gif|ico|jpg|jpeg|js|png|txt|svg|webp|woff|woff2|ttf|map|json)$)([^.]+$)/>",
          "target": "/index.html",
          "status": "200",
          "condition": null
        }
      ]
      ```

7. **Từ đó trở đi:** mỗi lần push lên nhánh đã kết nối, Amplify tự build và deploy lại. Riêng khi đổi biến môi trường, phải bấm **Redeploy this version** thì mới có hiệu lực.

## Thử các tính năng

- Bấm các gợi ý hoặc gõ câu hỏi → trợ lý trả lời sau khoảng 1 giây.
- Nút 📎 → chọn ảnh từ máy hoặc chụp ảnh (trên điện thoại), xem trước và xoá được trước khi gửi.
- Gõ **"thử cảnh báo"** → hiện thẻ cảnh báo (`AlertCard`) có 2 nút hành động.
- Bấm avatar tài khoản ở góc trên → đổi giữa 3 tài khoản mẫu (Minh, Lan, Cô Hà). Mỗi tài khoản có lời chào, thẻ tóm tắt và giọng trả lời riêng.
- Hỏi "Tháng này tôi tiêu bao nhiêu?" hoặc "Còn đủ tiền tới lương không?" → câu trả lời mock dùng số liệu tính từ giao dịch mẫu.
- Nút **+** → bắt đầu cuộc trò chuyện mới.
- Lịch sử chat được lưu trong `localStorage` theo từng tài khoản (tải lại trang vẫn còn).

## Cấu trúc thư mục

```
amplify.yml                   # Cấu hình build cho AWS Amplify Hosting
.env.example                  # Mẫu biến môi trường (VITE_API_URL)
docs/data-model.md            # Thiết kế bảng DynamoDB và các truy vấn
scripts/
├── export-seed.ts            # Xuất dữ liệu mẫu ra seed-data.json
└── seed-data.json            # Dữ liệu mẫu dạng item DynamoDB (có PK/SK)
src/
├── config.ts                 # Tên app, độ trễ mock, từ khoá cảnh báo, ...
├── types/
│   ├── index.ts              # Kiểu cho giao diện: ChatMessage, AlertData, DemoAccount
│   ├── models.ts             # Kiểu bản ghi DynamoDB: UserProfile, Transaction, Contact, ...
│   └── keys.ts               # Hàm tạo PK/SK
├── data/
│   ├── categories.ts         # Danh mục chi tiêu (hằng số, có icon)
│   ├── personas.ts           # 3 tài khoản mẫu: hồ sơ, người nhận, mẫu giao dịch, giọng trả lời
│   └── generate.ts           # Sinh ~30 giao dịch / 6 tuần cho mỗi tài khoản
├── services/chatService.ts   # ⭐ CHỖ DUY NHẤT GỌI TRỢ LÝ (mock hoặc API)
├── utils/                    # tính số dư/chi tiêu, format, markdown, ảnh, localStorage
├── hooks/useTheme.ts         # Theme sáng/tối
├── components/
│   ├── PhoneFrame.tsx        # Khung điện thoại (420px trên máy tính)
│   ├── Header.tsx            # Tên app, avatar trợ lý, chọn tài khoản, chat mới
│   ├── SummaryCard.tsx       # Số dư, đã chi, ngày lương (tính từ giao dịch)
│   ├── ChatWindow.tsx        # Danh sách tin nhắn, màn hình chào, tự cuộn
│   ├── MessageBubble.tsx     # Bong bóng chat (markdown, ảnh, giờ gửi)
│   ├── AlertCard.tsx         # Thẻ cảnh báo đặc biệt
│   ├── TypingIndicator.tsx   # "Đang trả lời…" (ba chấm nhảy)
│   ├── SuggestionChips.tsx   # Gợi ý câu hỏi cuộn ngang
│   ├── PersonaPicker.tsx     # Bảng chọn tài khoản mẫu
│   └── ChatInput.tsx         # Ô nhập tự giãn, đính kèm ảnh, nút gửi
└── App.tsx                   # Ghép các phần, quản lý trạng thái
```

## Đổi tên, màu sắc

- **Tên app:** sửa `appName` trong `src/config.ts`.
- **Màu:** sửa token `brand-*` (màu chủ đạo), `warn-*` (chỉ dùng cho cảnh báo) trong `tailwind.config.js`.
- **Sáng / tối:** các màu đổi theo theme (`surface`, `card`, `line`, `ink`, `brand-soft`, `brand-softer`, `brand-line`, `brand-fg`, `brand-accent`) được khai báo bằng biến CSS trong `src/index.css`: khối `:root` cho theme sáng, khối `.dark` cho theme tối. Nút mặt trời/mặt trăng trên thanh trên cùng dùng để chuyển theme. Lần đầu mở, app theo cài đặt của máy; sau khi bấm chọn thì lựa chọn được ghi nhớ (`src/hooks/useTheme.ts`).

## Dữ liệu mẫu và DynamoDB

- **Thiết kế bảng.** Bảng `ViBan` dùng single-table design, khoá `PK` + `SK`, chế độ provisioned 5 RCU / 5 WCU. Chi tiết và các truy vấn chính nằm trong [docs/data-model.md](docs/data-model.md).
- **Dữ liệu tài khoản mẫu.** Mỗi tài khoản trong `src/data/personas.ts` có hồ sơ, 3 người nhận và khoảng 30 giao dịch trong 6 tuần gần nhất. Ngày tháng tính lùi từ hôm nay.
- **Thẻ tóm tắt và câu trả lời mock** đều tính số liệu (số dư, đã chi tháng này, chi theo danh mục) từ các giao dịch đó, bằng các hàm trong `src/utils/finance.ts`.
- **Xuất dữ liệu cho DynamoDB.** Chạy `npm run seed:export` để tạo lại `scripts/seed-data.json`. File này chứa cùng dữ liệu ở dạng item DynamoDB, để sau này nạp vào bảng. App hiện **chưa** kết nối DynamoDB.

## Nối AI sau này – những chỗ cần thay

1. **API trợ lý:** đặt `VITE_API_URL` (xem phần Biến môi trường). `src/services/chatService.ts` đã có sẵn hàm `callChatApi`:
   - Gửi `POST ${VITE_API_URL}/chat` với body `{ userId, messages: [{ role, content }], image? }`.
   - Nhận về `{ reply: string }` (markdown).
   - Backend có thể dùng API Gateway + Lambda. Nhớ bật CORS cho domain Amplify.
2. **`src/data/personas.ts`:** khi có AI thì có thể bỏ trường `replies`. Hồ sơ (`profile.writingStyle`, `profile.spendingHabits`, …) dùng được để viết system prompt ở backend.
3. **Thẻ cảnh báo:** hiện chỉ hiển thị khi gõ "thử cảnh báo" (xem `DEMO_ALERT` và hàm `send` trong `src/App.tsx`). Sau này dữ liệu cảnh báo sẽ lấy từ bản ghi `RiskAlert` (xem `src/types/models.ts`). Lúc đó cần mở rộng kiểu trả về của `sendMessage`, hoặc thêm một hàm riêng.
4. **Ảnh:** ảnh được thu nhỏ (tối đa 1024px, JPEG) và chuyển thành data URL trước khi gửi (`src/utils/image.ts`). Theo mô hình dữ liệu, ảnh sẽ lưu trên S3 và chỉ lưu `imageKey` trong DynamoDB.
5. **Lưu trữ:** lịch sử chat hiện lưu trong `localStorage` (`src/utils/storage.ts`). Khi nối DynamoDB thì thay các hàm trong file này, ghi theo dạng bản ghi `MessageRecord`.

> Lưu ý: giao diện không dùng logo, tên hay hình ảnh của bất kỳ thương hiệu thật nào. Dữ liệu tài khoản đều là dữ liệu giả.
