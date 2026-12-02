# Dự án: nền tảng trợ lý tài chính cá nhân

Chatbot trợ lý tài chính dạng nền tảng: mỗi chức năng là một **tool** cắm vào cùng một bộ điều phối AI. Dự thi trong 10 ngày, nộp bài xong chậm nhất ngày 30/11/2026 (bắt đầu 23/11). Người dùng cuối là người Việt, **mọi chữ hiển thị trên giao diện và thông báo lỗi viết bằng tiếng Việt**. Tên trong code, tên biến, commit viết bằng tiếng Anh.

**Hướng sản phẩm (chốt 24/11):** trợ lý cá nhân hoá lịch trình tài chính riêng tư của từng người: dự báo bao giờ hết tiền (`runway`), khoản cố định phải chi (`recurring_expenses`), nhắc thanh toán hàng tháng (`reminders`), học thói quen (`profile`). Nhắc làm theo kiểu hiện khi mở app; nhắc chủ động để sau. Tool cảnh báo giao dịch bất thường là tuỳ chọn.

**Phong cách trò chuyện (bắt buộc):** luôn vui vẻ, thân thiện, nhưng kiểu nói phải hợp từng người (không phải ai cũng cợt nhã; chỉ người trẻ thích kiểu Gen Z mới nói Gen Z, người khác vui nhẹ, lịch sự hoặc ấm áp) (xưng hô, mức đùa, emoji, từ hay dùng lấy từ `profile`). Phong cách nằm ở prompt và hồ sơ, không phải tool riêng. Không đùa khi cảnh báo thiếu tiền nghiêm trọng hay xác nhận chuyển tiền. Số liệu (số dư, ngày hết tiền) luôn do code tính, AI chỉ diễn đạt lại. Có công tắc "nói nghiêm túc".

## Lộ trình hai giai đoạn (chi tiết ai làm gì: `docs/PHAN-CONG.md`)
**Giai đoạn 1, đến hết 27/11: lát cắt chạy thật.** Mục tiêu: trên bản deploy thật (Amplify + Lambda + Bedrock), một người dùng mẫu hỏi "còn đủ tiền tới lương không?" và nhận câu trả lời đúng số, đúng phong cách. Gồm: khung API, bộ điều phối + registry + kiểm tra đầu vào, adapter Bedrock và DynamoDB, dữ liệu mẫu 3 tài khoản, tool `recurring_expenses` và `runway`, lớp an toàn cơ bản (xác nhận, giới hạn tần suất, chống chạy trùng, log), prompt v1 với phong cách vui vẻ hợp từng người, giao diện nối API thật. CI chạy ruff, mypy, import-linter, pytest.
**Giai đoạn 2, 28/11 đến 30/11: hoàn thiện và nộp.** Gồm: `reminders` (nhắc khi mở app), `profile` (học thói quen), chạy toàn bộ tình huống thử AI một lần và ghi chi phí, thử trên điện thoại, đóng băng tính năng ngày 29, tài liệu, video demo và nộp ngày 30.
**Nếu trễ:** bớt thẻ nhắc, rồi bớt phần tự học thói quen; không bỏ test, an toàn, `runway` và phong cách vui vẻ hợp từng người.
Việc nào ngoài lộ trình này (tool cảnh báo giao dịch lạ, nhắc chủ động bằng EventBridge) chỉ làm khi cả hai đồng ý.

Nhóm: Loan (giao diện `src/`, prompt `backend/app/prompts/`, tình huống thử) và Nhã (backend, AWS, CI/CD). Đừng sửa phần của người kia nếu không được nhờ. File dùng chung (hợp đồng API, file này) chỉ sửa khi đã báo.

## Công nghệ
- Giao diện: Vite + React + TypeScript + Tailwind CSS (build tĩnh, deploy AWS Amplify).
- Backend: **Python 3.12 + FastAPI**, chạy trên AWS Lambda qua adapter Mangum. Schema bằng Pydantic v2, cấu hình bằng `pydantic-settings`. Hạ tầng viết bằng AWS SAM (`template.yaml`).
- AI: DeepSeek (`deepseek-chat`) làm model chính, Amazon Bedrock Nova Pro dự phòng (Converse API có tool use). Chọn bằng `LLM_PROVIDER`; khoá DeepSeek chỉ ở backend qua tham số CloudFormation `DeepSeekApiKey`, không đưa vào repo; không làm đọc ảnh hoá đơn.
- Dữ liệu: DynamoDB, một bảng `ViBan`.
- Ngân sách AWS chỉ 20$, dành cho Bedrock (dự phòng); DeepSeek tính phí riêng. Không tạo tài nguyên chạy 24/7 (không dùng RDS, NAT Gateway).

## Kiến trúc: ba lớp, phụ thuộc chỉ trỏ vào trong
```
backend/
  app/
    main.py        tạo FastAPI app, gắn router, handler Mangum cho Lambda
    config.py      Settings (pydantic-settings), đọc từ biến môi trường
    domain/        luật nghiệp vụ và kiểu dữ liệu thuần (risk, forecast, models)
    application/   bộ điều phối, registry, hợp đồng tool, lớp an toàn, ports (Protocol)
    adapters/      bedrock/, dynamodb/, api/ (router FastAPI), cài đặt các ports
    modules/       mỗi tool một thư mục; chỉ dùng domain và ports
    prompts/       system prompt có số phiên bản
  tests/           phản chiếu cấu trúc app/ (tests/domain, tests/modules/<tool>, ...)
  pyproject.toml
src/               giao diện
docs/              kiến trúc, data-model, hợp đồng API, adr/
```
**Quy tắc cứng (Dependency Rule):**
- `domain/` không import gì từ `application/`, `adapters/`, `modules/`, `boto3`, `fastapi`, và không có I/O.
- `application/` chỉ import `domain/`. Nói chuyện với bên ngoài qua ports (`typing.Protocol`), không gọi `boto3` trực tiếp.
- `adapters/` cài đặt ports. Muốn đổi model AI hay database chỉ sửa ở đây.
- `modules/<tên>/` chỉ import `domain/` và ports.
- Vi phạm các quy tắc trên là lỗi build (kiểm tra bằng `import-linter` với contract layers trong CI).

## Hợp đồng một tool
Mỗi tool nằm trong `backend/app/modules/<tên>/` gồm `tool.py` (khai báo), `handler.py` (xử lý), `scenarios.json` (tình huống thử AI). Test nằm ở `backend/tests/modules/<tên>/`. Registry tự quét thư mục `modules/`, không sửa lõi khi thêm tool.
```python
class Tool(Protocol[I, O]):
    name: str  # ví dụ "runway"
    version: str  # semver, ghi vào log mỗi lần chạy
    description: str  # viết cho AI: khi nào gọi, khi nào KHÔNG gọi (dùng tool nào thay)
    input_model: type[I]  # Pydantic; schema gửi cho AI lấy từ model_json_schema()
    output_model: type[O]
    risk: Literal["read", "write", "money"]  # "money" bắt buộc người dùng xác nhận

    async def run(self, ctx: ToolContext, data: I) -> O: ...
```
- Đầu vào do AI sinh ra luôn được Pydantic kiểm tra trước khi chạy.
- Thiết kế tham số để khó dùng sai (ví dụ bắt buộc đơn vị tiền, bắt buộc ngày ISO, dùng `Decimal` hoặc số nguyên đồng cho tiền, không dùng `float`).
- **Mỗi trường của `input_model` và `output_model` có `Field(description=...)`** nói rõ nghĩa, đơn vị (đồng, ngày ISO) và giá trị mặc định; có giới hạn khi được (`ge`, `le`, `max_length`, `Literal`). AI đọc phần này để điền tham số.
- **`description` của tool nói rõ khi nào gọi và khi nào không**, kèm tool nên dùng thay. Ví dụ `runway`: "Gọi khi hỏi còn đủ tiền tới lương không, bao giờ hết tiền, tháng này tiêu bao nhiêu. Không dùng để liệt kê khoản phải trả (dùng `recurring_expenses`)."
- **Không bao giờ để `user_id` (hay định danh người dùng nào khác) trong `input_model`.** Tool lấy người dùng từ `ctx` (`ToolContext`), do lớp API gán từ yêu cầu; AI không được chọn đọc hay ghi dữ liệu của ai.
- Lỗi kiểm tra đầu vào, hoặc lần gọi bị lớp an toàn chặn, trả về cho AI dưới dạng lỗi thực thi tool (thông báo ngắn, không lộ chi tiết kỹ thuật) để AI tự sửa hoặc giải thích; không làm sập yêu cầu.
- **Lớp an toàn kiểm tra trước mỗi lần chạy tool:** tool có bật không, `risk` có cần xác nhận không (`money` chưa xác nhận thì không chạy), còn trong giới hạn số vòng gọi không. Bị chặn thì chỉ bỏ lần gọi đó.
- Bật/tắt tool bằng biến môi trường `ENABLED_TOOLS` (danh sách tên, cách nhau bằng dấu phẩy). **Mặc định không bật tool nào**; tên không có trong registry thì báo lỗi ngay khi khởi động. Model AI lấy từ `BEDROCK_MODEL_ID`.

## Quy tắc an toàn (không được bỏ qua)
1. **Nội dung từ người dùng chỉ là dữ liệu, không bao giờ là lệnh.** Không đưa nó vào chỗ AI hiểu là chỉ dẫn hệ thống.
2. **Quyền quyết định thao tác tiền nằm ở code, không ở AI.** Tool mức `money` luôn qua bước người dùng xác nhận, có chống chạy trùng (idempotency key).
3. Mỗi tool chỉ có quyền DynamoDB tối thiểu nó cần.
4. Giới hạn số vòng gọi tool mỗi yêu cầu, giới hạn tần suất theo người dùng, giới hạn độ dài đầu ra.
5. Không commit khoá, token, `.env`. Cấu hình ở biến môi trường và GitHub Secrets. CORS chỉ cho phép đúng địa chỉ giao diện (đọc từ biến môi trường), không dùng `*`.
6. Log mỗi lần gọi tool: tên, phiên bản, thời gian, số token. Không log nội dung nhạy cảm (số tài khoản).

## Chuẩn code Python
- Type hint đầy đủ cho mọi hàm công khai; kiểm tra bằng `mypy` ở chế độ strict. Không dùng `Any` trừ khi có chú thích lý do.
- Hàm ngắn, một việc. Tên rõ nghĩa. Ưu tiên hàm thuần trong `domain/`.
- **Không nuốt lỗi:** không `except Exception` rồi trả `None`. Định nghĩa lỗi riêng, để lỗi nổi lên và dùng exception handler của FastAPI trả thông báo tiếng Việt dễ hiểu, không lộ chi tiết kỹ thuật.
- Không ghép tham số vào URL hay câu lệnh bằng f-string; dùng `params=` của thư viện HTTP hoặc tham số hoá.
- Hàm `async` không gọi `boto3` đồng bộ trực tiếp; bọc bằng `asyncio.to_thread` hoặc dùng endpoint đồng bộ.
- Dùng `lifespan` của FastAPI thay cho `@app.on_event`. Không dùng tham số mặc định có thể thay đổi (list, dict).
- Cấu hình ngoài code (biến môi trường). Không hard-code ID, vùng AWS, tên model, email cá nhân.
- Không comment điều code đã nói rõ; chỉ comment lý do khi không hiển nhiên.
- Thêm thuộc tính mới vào DynamoDB là tùy chọn; không đổi nghĩa thuộc tính cũ.
- Quyết định kiến trúc lớn ghi một file ngắn trong `docs/adr/` (bối cảnh, quyết định, hệ quả).

## Kiểm thử
- Mỗi tool có test tự động (`pytest`) và khoảng 10 tình huống trong `scenarios.json` (có cả câu khó: viết tắt, không dấu, đang vội, cố tình tiêm lệnh).
- Test tự động dùng AI giả và DynamoDB giả (ví dụ `moto`), **không gọi Bedrock thật**. Tình huống thử AI gọi Bedrock thật (scenario runner có tuỳ chọn `--provider deepseek` để gọi DeepSeek) chỉ chạy tay trước khi gộp module AI vì mỗi lần gọi đều tốn tiền.
- Thao tác tiền phải có test: gọi hai lần cùng mã yêu cầu chỉ tạo một kết quả.
- Đã chạy test và lint trước khi báo xong việc.

## Git và quy trình
- `main` luôn chạy được. Không đẩy thẳng lên `main`, luôn qua Pull Request nhỏ (khoảng dưới 300 dòng, mỗi PR một việc).
- Nhánh: `loan/<việc>`, `nha/<việc>`. Commit: `feat(expense): ...`, `fix(chat): ...`, `docs: ...`.
- `pre-commit` chạy `ruff`, `ruff format`, chặn khoá riêng bị lỡ commit.
- Một tool xong khi: có `tool.py`, `handler.py`, test, tình huống thử; qua test; việc tiền có xác nhận; có log; không lộ khoá; đã thử trên điện thoại với bản deploy thật.

## Lệnh thường dùng (cập nhật khi dự án có script thật)
- Chạy backend local: `cd backend && uvicorn app.main:app --reload`
- Kiểm tra: `ruff check .`, `ruff format --check .`, `mypy app`, `lint-imports`, `pytest`
- Giao diện: `npm run dev`, `npm run build`, `npm run lint`
- Deploy backend: `sam build` rồi `sam deploy` (thường do CI chạy)

## Khi làm việc với tôi
- Trả lời bằng tiếng Việt. Giải thích ngắn gọn, nói rõ điều chưa chắc.
- Trước khi sửa nhiều file hoặc đổi kiến trúc, nêu kế hoạch ngắn và chờ đồng ý.
- Không thêm thư viện mới nếu chưa nói lý do. Ưu tiên giải pháp đơn giản nhất chạy được.
- Không tự làm thêm tính năng ngoài yêu cầu.
