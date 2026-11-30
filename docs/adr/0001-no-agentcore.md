# ADR 0001: Không dùng Amazon Bedrock AgentCore, giữ FastAPI + Lambda + Bedrock Converse

- Ngày: 27/11/2026
- Trạng thái: đã chấp nhận (Nhã đồng ý ngày 30/11/2026)
- Người viết: Loan

## Bối cảnh

Nhóm đã đọc hai repo mẫu của AWS để xem có nên dùng AgentCore cho Ví Bạn không:

- `aws-samples/sample-multi-agent-orchestration-chat-on-agentcore`: nền tảng chat cho cả tổ chức. Người dùng tự tạo và chia sẻ agent, gắn tool (chạy lệnh, tìm web, GitHub), kích hoạt agent theo lịch hoặc sự kiện, chạy chuỗi nhiều agent kéo dài nhiều giờ. Dùng TypeScript, CDK, Cognito, AppSync, EventBridge, DynamoDB, S3, AgentCore Runtime/Gateway/Memory, Strands Agents SDK. README của họ ước tính khoảng 84 USD/tháng cho 100 phiên chat.
- `awslabs/agentcore-samples`: bộ ví dụ chính thức cho từng tính năng của AgentCore. Gần bài nhất là `02-use-cases/01-conversational-agents/finance-personal-assistant` (agent ngân sách, agent cổ phiếu, agent điều phối, Bedrock Guardrails) và `01-features/01-harness/02-use-cases/05-refund-desk-hooks` (hook kiểm tra luật trước và sau mỗi lần gọi tool).

Ràng buộc của Ví Bạn: nộp bài 30/11/2026, giai đoạn 1 hết 27/11; ngân sách AWS 20 USD, dành cho Bedrock; chỉ có 4 tool nhỏ (`runway`, `recurring_expenses`, `reminders`, `profile`); kiến trúc FastAPI + Lambda + Bedrock Converse đã chốt trong `CLAUDE.md`.

## Quyết định

1. Không dùng AgentCore (Runtime, Gateway, Memory, Harness) và không dùng Strands Agents SDK. Giữ một bộ điều phối duy nhất trong `backend/app/application/`, gọi Bedrock Converse qua adapter.
2. Không làm nhiều agent. Bốn tool nhỏ chỉ cần một bộ điều phối; nhiều agent tốn token gấp nhiều lần mà không thêm giá trị.
3. Học các cách làm sau và ghi vào hợp đồng tool trong `CLAUDE.md`:
   - Mỗi trường đầu vào và đầu ra có mô tả và giới hạn (như `zod` `.describe()` trong `packages/libs/tool-definitions/` của repo multi-agent).
   - `description` của tool nói rõ khi nào gọi và khi nào không.
   - Không để định danh người dùng trong đầu vào của tool; lấy từ ngữ cảnh yêu cầu (như `getCurrentContext().userId` trong `s3-list-files.ts`).
   - `ENABLED_TOOLS` mặc định không bật gì (như `selectEnabledTools` trong `tools-builder.ts`).
   - Lớp an toàn kiểm tra trước mỗi lần chạy tool; bị chặn thì chỉ bỏ lần gọi đó (như hook `before_tool_call` của Refund Desk).
4. Cân nhắc ở giai đoạn 2 (Nhã quyết, sau khi kiểm tra giá): gắn Bedrock Guardrails với bộ lọc `PROMPT_ATTACK` vào lời gọi Converse, như `utils/guardrail.py` của ví dụ finance.

## Hệ quả

- Không thêm thư viện hay dịch vụ mới; không đổi kiến trúc trước hạn giai đoạn 1.
- Chi phí chỉ còn Bedrock và vài dịch vụ trả theo lần gọi, không có tài nguyên chạy liên tục.
- Phải tự làm những gì AgentCore có sẵn: lưu lịch sử hội thoại (DynamoDB), ghi nhớ thói quen (tool `profile`), log và đo token. Phạm vi của Ví Bạn nhỏ nên làm tay vẫn vừa sức.
- Không chép từ các mẫu: tiền kiểu `float` và tính theo USD (`monthly_income: float` ở lab 1 của ví dụ finance, `amount` kiểu `number` ở Refund Desk). Ví Bạn luôn dùng số nguyên đồng. Cũng không chép kiểu tool trả mọi lỗi thành chuỗi `"Error: ..."` (thấy ở tool của repo multi-agent): Ví Bạn dùng lớp lỗi riêng, để lỗi nổi lên rồi mới chuyển thành lỗi tool có cấu trúc cho AI.
- Kiến trúc ba lớp và ports giữ cửa mở: sau cuộc thi, nếu cần nhiều agent hay bộ nhớ dài hạn, có thể chuyển sang AgentCore bằng cách viết adapter mới, không phải viết lại `domain/` và `modules/`.
