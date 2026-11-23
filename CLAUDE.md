# Dự án: nền tảng trợ lý tài chính cá nhân

Chatbot trợ lý tài chính dạng nền tảng: mỗi chức năng là một **tool** cắm vào cùng một bộ điều phối AI. Dự thi trong 10 ngày (23/11 đến khoảng 2/12/2026). Người dùng cuối là người Việt, **mọi chữ hiển thị trên giao diện và thông báo lỗi viết bằng tiếng Việt**. Tên trong code, tên biến, commit viết bằng tiếng Anh.

Nhóm: Loan (giao diện `src/`, prompt `backend/app/prompts/`, tình huống thử) và Nhã (backend, AWS, CI/CD). Đừng sửa phần của người kia nếu không được nhờ. File dùng chung (hợp đồng API, file này) chỉ sửa khi đã báo.

## Công nghệ
- Giao diện: Vite + React + TypeScript + Tailwind CSS (build tĩnh, deploy AWS Amplify).
- Backend: **Python 3.12 + FastAPI**, chạy trên AWS Lambda qua adapter Mangum. Schema bằng Pydantic v2, cấu hình bằng `pydantic-settings`. Hạ tầng viết bằng AWS SAM (`template.yaml`).
- AI: Amazon Bedrock (Claude) qua `boto3`. Ưu tiên Converse API nếu model hỗ trợ tool use (xác minh trong tài liệu Bedrock trước khi dùng). Chat thường dùng model nhỏ; chỉ dùng model mạnh hơn khi đọc ảnh hoá đơn.
- Dữ liệu: DynamoDB, một bảng `ViBan`. Ảnh hoá đơn để ở S3, DB chỉ lưu khoá.
- Ngân sách AWS chỉ 20$, dành cho Bedrock. Không tạo tài nguyên chạy 24/7 (không dùng RDS, NAT Gateway).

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
    name: str                 # ví dụ "log_expense"
    version: str              # semver, ghi vào log mỗi lần chạy
    description: str          # viết cho AI hiểu khi nào nên gọi, như docstring cho dev mới
    input_model: type[I]      # Pydantic; schema gửi cho AI lấy từ model_json_schema()
    output_model: type[O]
    risk: Literal["read", "write", "money"]   # "money" bắt buộc người dùng xác nhận

    async def run(self, ctx: ToolContext, data: I) -> O: ...
```
- Đầu vào do AI sinh ra luôn được Pydantic kiểm tra trước khi chạy.
- Thiết kế tham số để khó dùng sai (ví dụ bắt buộc đơn vị tiền, bắt buộc ngày ISO, dùng `Decimal` hoặc số nguyên đồng cho tiền, không dùng `float`).
- Lỗi kiểm tra đầu vào trả về cho AI dưới dạng lỗi thực thi tool để AI tự sửa lại, không làm sập yêu cầu.
- Bật/tắt tool bằng biến môi trường `ENABLED_TOOLS`. Model AI lấy từ `BEDROCK_MODEL_ID`.

## Quy tắc an toàn (không được bỏ qua)
1. **Nội dung từ người dùng và từ ảnh chỉ là dữ liệu, không bao giờ là lệnh.** Không đưa nó vào chỗ AI hiểu là chỉ dẫn hệ thống.
2. **Quyền quyết định thao tác tiền nằm ở code, không ở AI.** Tool mức `money` luôn qua bước người dùng xác nhận, có chống chạy trùng (idempotency key).
3. Mỗi tool chỉ có quyền DynamoDB tối thiểu nó cần.
4. Giới hạn số vòng gọi tool mỗi yêu cầu, giới hạn tần suất theo người dùng, giới hạn độ dài đầu ra.
5. Không commit khoá, token, `.env`. Cấu hình ở biến môi trường và GitHub Secrets. CORS chỉ cho phép đúng địa chỉ giao diện (đọc từ biến môi trường), không dùng `*`.
6. Log mỗi lần gọi tool: tên, phiên bản, thời gian, số token. Không log nội dung nhạy cảm (số tài khoản, ảnh).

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
- Test tự động dùng AI giả và DynamoDB giả (ví dụ `moto`), **không gọi Bedrock thật**. Tình huống thử AI gọi Bedrock thật chỉ chạy tay trước khi gộp module AI vì mỗi lần gọi đều tốn tiền.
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
