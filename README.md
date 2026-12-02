# Ví Bạn – Trợ lý tài chính cá nhân

Chatbot trợ lý tài chính cho người Việt, dạng app điện thoại. Trợ lý trả lời câu hỏi như "còn đủ tiền tới lương không?", "tuần này phải trả gì?" bằng số liệu thật của từng người, với giọng nói hợp từng người: Gen Z với bạn trẻ, lịch sự với người đi làm, lễ phép với người lớn tuổi.

**Số liệu luôn do code tính, AI chỉ diễn đạt lại.** Mỗi chức năng là một **tool** cắm vào bộ điều phối AI; AI chọn tool, code tính số dư, ngày hết tiền và các khoản đến hạn.

| Phần | Công nghệ |
|---|---|
| Giao diện (`src/`) | Vite + React + TypeScript + Tailwind CSS, deploy trên **AWS Amplify Hosting** |
| Backend (`backend/`) | Python 3.12 + FastAPI trên **AWS Lambda** (Mangum), hạ tầng viết bằng AWS SAM (`template.yaml`) |
| AI | **DeepSeek** (`deepseek-chat`) làm model chính, **Amazon Bedrock** (Amazon Nova Pro) dự phòng; có tool use |
| Dữ liệu | **Amazon DynamoDB**, một bảng `ViBan` ([docs/data-model.md](docs/data-model.md)) |

**Tool:** `runway` (dự báo bao giờ hết tiền, đủ tới lương không), `recurring_expenses` (khoản cố định, sắp đến hạn, quá hạn), `can_afford` (mua một món có còn đủ tới lương không), `split_bill` (chia tiền nhóm, gợi ý lời nhắc đòi tiền), `savings_challenge` (thử thách tiết kiệm giữ chuỗi) và `spending_breakdown` (tháng này tiêu vào đâu, so với tháng trước). Tool nào chạy do `ENABLED_TOOLS` quyết định. Lời nhắc người dùng tự thêm qua giao diện được lưu vào DynamoDB, nên trợ lý cũng đọc được.

**Tài liệu:** hợp đồng API [docs/api-contract.md](docs/api-contract.md) · deploy backend [backend/DEPLOY.md](backend/DEPLOY.md) · quản lý ngân sách 20$ [docs/quan-ly-chi-phi.md](docs/quan-ly-chi-phi.md) · tài khoản mẫu [docs/sample-personas.md](docs/sample-personas.md) · phân công [docs/PHAN-CONG.md](docs/PHAN-CONG.md) · quyết định kiến trúc [docs/adr/](docs/adr/).

## Chạy thử giao diện

Cần Node.js 18 trở lên. Backend chạy ở máy: xem [backend/DEPLOY.md](backend/DEPLOY.md).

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
| `VITE_API_URL` | Địa chỉ API backend (output `ApiUrl` của `sam deploy`), không có `/` ở cuối. **Để trống thì app chạy bằng dữ liệu mẫu ở máy.** Có giá trị thì app gọi `/chat`, `/users/{id}/summary` và `/users/{id}/reminders`. |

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

- **Hỏi trợ lý:** bấm gợi ý hoặc gõ câu hỏi, ví dụ "Còn đủ tiền tới lương không?", "Tuần này phải trả gì?", "bao giờ t hết tiền".
- **Đổi tài khoản mẫu:** bấm avatar ở góc trên để đổi giữa Minh (sinh viên, sắp hết tiền), Lan (người đi làm, dư tiền) và Cô Hà (hưu trí). Mỗi người có lời chào, số liệu và giọng trả lời riêng.
- **Thẻ tóm tắt:** số dư, đã chi tháng này, ngày lương. Nút con mắt trong ô Số dư để ẩn số tiền. Dòng "Hết tiền…" hoặc "Đủ tới lương…" mở biểu đồ số dư dự báo từng ngày; chạm vào cột để xem số của ngày đó. Ngay dưới là **mức tiêu tối đa mỗi ngày** để đủ tới lương (đã trừ khoản cố định), hoặc báo "không tiêu gì vẫn thiếu…" nếu không đủ.
- **Thẻ nhắc khi mở app:** khoản quá hạn và khoản đến hạn trong 7 ngày. Có khoản quá hạn thì thẻ chuyển đỏ và không đùa.
- **Tự thêm lời nhắc:** nút **+** bên trái ô nhắn. Bấm vào một dòng trong thẻ nhắc để sửa hoặc xoá (nút Xoá phải bấm hai lần).
- **Không đùa khi nghiêm trọng:** prompt bắt trợ lý bỏ đùa và emoji khi nói về thiếu tiền hay khoản quá hạn, kể cả với người thích kiểu Gen Z.
- **Cuộc trò chuyện mới:** nút **+** ở góc trên bên phải.
- **Không có backend:** cạnh tên app hiện huy hiệu **"Dữ liệu thử"**. Câu trả lời, thẻ và biểu đồ lấy từ dữ liệu mẫu ở máy, cùng số với dữ liệu nạp vào DynamoDB. Lời nhắc tự thêm, sửa, xoá chỉ có hiệu lực tới khi tải lại trang.
- Gõ **"thử cảnh báo"** để xem thẻ cảnh báo (`AlertCard`).

## Cấu trúc thư mục

```
amplify.yml                   # Cấu hình build cho AWS Amplify Hosting
template.yaml                 # Hạ tầng AWS SAM: Lambda, HTTP API, bảng DynamoDB
backend/                      # FastAPI + bộ điều phối AI + tool (xem CLAUDE.md, backend/DEPLOY.md)
├── app/domain/               # Luật nghiệp vụ thuần: dự báo số dư, lịch trả tiền
├── app/application/          # Bộ điều phối, registry tool, lớp an toàn, ports
├── app/adapters/             # DeepSeek, Bedrock, DynamoDB, router FastAPI
├── app/modules/              # Mỗi tool một thư mục: tool.py, handler.py, scenarios.json
├── app/prompts/              # System prompt có số phiên bản
└── tools/                    # Nạp dữ liệu mẫu, chạy tình huống thử AI
docs/                         # Hợp đồng API, mô hình dữ liệu, chi phí, ADR
scripts/
├── seed/                     # Bộ sinh dữ liệu mẫu (Python)
├── seed-data.json            # Dữ liệu mẫu dạng bản ghi DynamoDB (có PK/SK)
└── seed-expectations.json    # Đáp án đúng để kiểm tra số liệu của trợ lý
src/
├── config.ts                 # Tên app, độ trễ mock, từ khoá cảnh báo, ...
├── types/                    # Kiểu cho giao diện và bản ghi DynamoDB
├── data/
│   ├── personas.ts           # 3 tài khoản mẫu: hồ sơ, giọng trả lời, câu trả lời mẫu
│   └── seed.ts               # Đọc scripts/seed-data.json cho chế độ không có backend
├── services/                 # Gọi backend theo docs/api-contract.md, rơi về dữ liệu mẫu khi lỗi
│   ├── apiClient.ts
│   ├── chatService.ts        # POST /chat
│   ├── summaryService.ts     # GET /users/{id}/summary
│   └── reminderService.ts    # GET, POST, PATCH, DELETE /users/{id}/reminders
├── hooks/                    # useSummary, useReminders, useTheme
├── utils/                    # Dự báo số dư, định dạng tiền, markdown, localStorage
├── components/
│   ├── Header.tsx            # Tên app, chọn tài khoản, sáng/tối, chat mới
│   ├── SummaryCard.tsx       # Số dư, đã chi, ngày lương, dòng dự báo
│   ├── BalanceForecastChart.tsx, ForecastSheet.tsx  # Biểu đồ số dư từng ngày
│   ├── ReminderCard.tsx      # Thẻ nhắc khi mở app
│   ├── ReminderSheet.tsx     # Bảng thêm, sửa, xoá lời nhắc
│   ├── ChatWindow.tsx, MessageBubble.tsx, ChatInput.tsx, ...
└── App.tsx                   # Ghép các phần
```

## Đổi tên, màu sắc

- **Tên app:** sửa `appName` trong `src/config.ts`.
- **Màu:** sửa token `brand-*` (màu chủ đạo), `warn-*` (chỉ dùng cho cảnh báo) trong `tailwind.config.js`.
- **Sáng / tối:** các màu đổi theo theme (`surface`, `card`, `line`, `ink`, `brand-soft`, `brand-softer`, `brand-line`, `brand-fg`, `brand-accent`) được khai báo bằng biến CSS trong `src/index.css`: khối `:root` cho theme sáng, khối `.dark` cho theme tối. Nút mặt trời/mặt trăng trên thanh trên cùng dùng để chuyển theme. Lần đầu mở, app theo cài đặt của máy; sau khi bấm chọn thì lựa chọn được ghi nhớ (`src/hooks/useTheme.ts`).

## Dữ liệu mẫu và DynamoDB

- **Thiết kế bảng.** Bảng `ViBan` dùng single-table design, khoá `PK` + `SK`, chế độ provisioned 5 RCU / 5 WCU. Chi tiết và các truy vấn chính nằm trong [docs/data-model.md](docs/data-model.md).
- **Dữ liệu mẫu cho DynamoDB.** `scripts/seed-data.json` chứa 3 tài khoản `minh`, `lan`, `co-ha` ở dạng bản ghi DynamoDB. Đáp án kiểm tra nằm trong `scripts/seed-expectations.json`. Hồ sơ, kịch bản và câu hỏi nên thử của từng người: [docs/sample-personas.md](docs/sample-personas.md).
- **Sinh lại dữ liệu** bằng bộ sinh Python (chỉ dùng thư viện chuẩn):

  ```bash
  python3.12 -m venv .venv && .venv/bin/pip install ruff pytest   # một lần
  .venv/bin/python -m scripts.seed [--today YYYY-MM-DD]            # ghi 2 file JSON
  .venv/bin/python -m pytest scripts -q                            # kiểm tra
  ```

- **Dữ liệu cho chế độ không có backend.** Giao diện đọc thẳng `scripts/seed-data.json` và `scripts/seed-expectations.json` (`src/data/seed.ts`), nên số trên thẻ, biểu đồ và câu trả lời mẫu trùng với số backend tính từ DynamoDB.

## Backend và AI

- **Luồng một câu hỏi:** giao diện gửi `POST /chat` → bộ điều phối gửi câu hỏi và danh sách tool cho model (DeepSeek, hoặc Bedrock khi dự phòng) → AI chọn tool → code chạy tool, tính số → AI diễn đạt lại theo giọng của từng người.
- **An toàn:**
  - Tin nhắn người dùng chỉ là dữ liệu, không bao giờ là lệnh.
  - Tool không nhận `userId` từ AI, chỉ đọc dữ liệu của đúng người đang dùng.
  - Giới hạn số vòng gọi tool và độ dài câu trả lời.
  - Giới hạn tần suất theo người dùng, chống chạy trùng bằng `requestId`.
- **Giao diện chịu lỗi:** backend chưa chạy (lỗi mạng, hết 30 giây, 404, 405, 502–504) thì tự rơi về dữ liệu mẫu. Lỗi đúng dạng (400, 409, 429, 500) thì hiện thông báo tiếng Việt từ backend.
- **Kiểm tra:** CI chạy `ruff`, `mypy` (strict), `import-linter` (giữ đúng ba lớp phụ thuộc) và `pytest` với AI giả và DynamoDB giả (`moto`), không gọi model thật. Tình huống thử AI (`backend/app/modules/*/scenarios.json`) chạy tay với model thật (DeepSeek hoặc Bedrock) bằng `backend/tools/run_scenarios.py`.

## Thư viện và công cụ

Chỉ dùng thư viện mã nguồn mở có giấy phép cho phép dùng thương mại (MIT, Apache-2.0, BSD).

**Giao diện** (`package.json`)

| Thư viện | Phiên bản | Giấy phép | Dùng để |
|---|---|---|---|
| React, React DOM | 18.3 | MIT | Dựng giao diện |
| Vite, @vitejs/plugin-react | 5.4, 4.7 | MIT | Chạy thử và build |
| TypeScript | 5.6 | Apache-2.0 | Kiểu dữ liệu |
| Tailwind CSS, PostCSS, Autoprefixer | 3.4, 8.5, 10.7 | MIT | Giao diện, màu sáng/tối |

**Backend** (`backend/pyproject.toml`)

| Thư viện | Giấy phép | Dùng để |
|---|---|---|
| FastAPI, Pydantic, pydantic-settings | MIT | API, kiểm tra đầu vào, cấu hình |
| Mangum | MIT | Chạy FastAPI trên AWS Lambda |
| boto3 | Apache-2.0 | Gọi Amazon Bedrock và DynamoDB |
| pytest, mypy, ruff, boto3-stubs | MIT | Test, kiểm tra kiểu, lint |
| moto | Apache-2.0 | DynamoDB giả trong test |
| import-linter | BSD-2-Clause | Giữ đúng ba lớp phụ thuộc |
| httpx, uvicorn | BSD-3-Clause | Gọi API trong test, chạy backend ở máy |

**Dịch vụ và công cụ AI**

| Công cụ | Dùng để |
|---|---|
| **DeepSeek** (`deepseek-chat`) | AI chính của trợ lý khi chạy thật: chọn tool và diễn đạt câu trả lời. Nội dung chat được gửi tới API DeepSeek (dữ liệu trong bản demo là dữ liệu mẫu) |
| **Amazon Bedrock, model Amazon Nova Pro** | Dự phòng khi DeepSeek lỗi hoặc thiếu khoá |
| **Claude Code** (Anthropic) | Trợ lý lập trình khi làm bài: viết và review code, tài liệu, test. Mọi thay đổi đi qua Pull Request do nhóm gộp; backend chạy CI (ruff, mypy, import-linter, pytest) trước khi gộp. Claude không phải model chạy khi người dùng chat. |
| AWS Amplify, Lambda, API Gateway, DynamoDB, CloudWatch | Hạ tầng chạy app (xem `template.yaml`) |

## Hướng phát triển

Những phần đã thiết kế nhưng chưa làm trong 10 ngày thi, xếp theo thứ tự nên làm:

1. **"Hôm nay còn được tiêu bao nhiêu".** Lấy mức tiêu tối đa mỗi ngày (đã có trên thẻ tóm tắt) trừ số đã tiêu hôm nay, hiện thành một con số duy nhất.
2. **Hỏi "nếu…thì…".** Tool `runway` nhận mức tiêu giả định (`dailySpend`, số nguyên đồng) và trả mức tiêu tối đa mỗi ngày; code tính lại ngày hết tiền, AI không tự tính. Trên biểu đồ có thanh kéo mức tiêu mỗi ngày.
3. **Ghi khoản chi nhanh** bằng nút **+** (danh mục, số tiền), để số dư và dự báo đổi theo chi tiêu thật.
4. **Gợi ý cắt theo danh mục:** "bớt 30.000đ/ngày ở Ăn uống là đủ tới lương", dựa trên nhóm chi nhiều nhất mà code đã tính.
5. **Nhập khoản thu và tự tính lại dự báo** (thưởng, tiền gia đình gửi). Khoản thu phải lưu ở backend và tool `runway` cộng vào, để màn hình và trợ lý cùng một con số.
6. **Tool `profile` (học thói quen).** Hiện giọng nói và thói quen chi tiêu lấy từ hồ sơ có sẵn (`writingStyle`, `spendingHabits`). Tool này sẽ tự cập nhật hồ sơ từ giao dịch và cách người dùng nhắn.
7. **Cảnh báo tiêu vượt khi mở app** ("hôm qua tiêu vượt mức mỗi ngày"), dùng thẻ cảnh báo có sẵn (`AlertCard`).
8. **Đánh dấu "Đã trả" lưu ở backend.** Thêm, sửa, xoá lời nhắc đã lưu thật; riêng nút "Đã trả" hiện chỉ ẩn khoản đó trên máy trong phiên đang dùng.
9. **Nhắc chủ động** trước hạn thanh toán bằng Amazon EventBridge, thay vì chỉ hiện thẻ khi mở app.
10. **Cảnh báo giao dịch bất thường, quỹ mục tiêu, chia tiền với bạn cùng phòng, tóm tắt cuối tháng.**

> Lưu ý: giao diện không dùng logo, tên hay hình ảnh của bất kỳ thương hiệu thật nào. Dữ liệu tài khoản đều là dữ liệu giả.
