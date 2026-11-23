# Ví Bạn – Trợ lý tài chính cá nhân (giao diện)

Giao diện web app chatbot trợ lý tài chính cá nhân, dạng điện thoại. **Giai đoạn này chỉ có frontend tĩnh**: chưa gọi AI, chưa có backend/database. Trợ lý trả lời bằng câu trả lời giả lập (mock).

Công nghệ: Vite + React + TypeScript + Tailwind CSS.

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

## Deploy lên Azure Static Web Apps

- App location: `/`
- Output location: `dist`
- Build command: `npm run build`

File `staticwebapp.config.json` (có ở thư mục gốc và trong `public/` nên được chép vào `dist/`) đã cấu hình chuyển mọi route về `index.html`.

## Thử các tính năng

- Bấm các gợi ý hoặc gõ câu hỏi → trợ lý trả lời sau khoảng 1 giây.
- Nút 📎 → chọn ảnh từ máy hoặc chụp ảnh (trên điện thoại), xem trước và xoá được trước khi gửi.
- Gõ **"thử cảnh báo"** → hiện thẻ cảnh báo (`AlertCard`) có 2 nút hành động.
- Bấm avatar tài khoản ở góc trên → đổi giữa 3 tài khoản mẫu (Minh, Lan, Cô Hà). Mỗi tài khoản có lời chào, thẻ tóm tắt và giọng trả lời riêng.
- Nút **+** → bắt đầu cuộc trò chuyện mới.
- Lịch sử chat được lưu trong `localStorage` theo từng tài khoản (tải lại trang vẫn còn).

## Cấu trúc thư mục

```
src/
├── config.ts                 # Tên app, độ trễ mock, từ khoá cảnh báo, ...
├── types.ts                  # Kiểu dữ liệu: ChatMessage, Persona, AlertData
├── data/personas.ts          # 3 tài khoản mẫu + lời chào + câu trả lời mock
├── services/chatService.ts   # ⭐ CHỖ DUY NHẤT CẦN THAY ĐỂ NỐI AI
├── utils/                    # format tiền/giờ, markdown, xử lý ảnh, localStorage
├── components/
│   ├── PhoneFrame.tsx        # Khung điện thoại (420px trên máy tính)
│   ├── Header.tsx            # Tên app, avatar trợ lý, chọn tài khoản, chat mới
│   ├── SummaryCard.tsx       # Số dư, đã chi, ngày lương (thu gọn được)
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

## Nối AI sau này – những chỗ cần thay

1. **`src/services/chatService.ts`**: thay thân hàm `sendMessage(messages, personaId, image?)` bằng lời gọi API thật (ví dụ Azure Functions `/api/chat` → Azure OpenAI). Hàm vẫn trả về `Promise<string>` (nội dung markdown), nên giao diện không phải sửa. Mẫu code đã có sẵn trong phần chú thích đầu file. Phần `detectIntent` và các hàm mock bên dưới có thể xoá.
2. **`src/data/personas.ts`**: khi có AI thì có thể bỏ trường `replies`. Có thể dùng `name`, `age`, `job` và giọng văn của từng tài khoản để viết system prompt ở backend.
3. **Thẻ cảnh báo:** hiện chỉ hiển thị khi gõ "thử cảnh báo" (xem `DEMO_ALERT` và hàm `send` trong `src/App.tsx`). Sau này backend có thể trả về dữ liệu `AlertData` để hiển thị bằng `AlertCard`. Lúc đó cần mở rộng kiểu trả về của `sendMessage`, hoặc thêm một hàm riêng.
4. **Ảnh:** ảnh được thu nhỏ (tối đa 1024px, JPEG) và chuyển thành data URL trước khi gửi (`src/utils/image.ts`). Nếu API cần file gốc, có thể đổi sang gửi `FormData`.
5. **Lưu trữ:** hiện lưu trong `localStorage` (`src/utils/storage.ts`). Khi có database thì thay các hàm trong file này.

> Lưu ý: giao diện không dùng logo, tên hay hình ảnh của bất kỳ thương hiệu thật nào. Dữ liệu tài khoản đều là dữ liệu giả.
