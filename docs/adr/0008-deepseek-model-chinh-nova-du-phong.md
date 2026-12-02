# ADR 0008: DeepSeek là model chính, Amazon Nova Pro dự phòng

- Trạng thái: accepted. Thay phần "model chính" của ADR 0003 (ADR 0003 vẫn đúng về việc Nova Pro là phương án dự phòng).
- Ngày: 02/12/2026

## Bối cảnh

ADR 0003 chọn Amazon Nova Pro qua Bedrock làm model trả lời khi người dùng chat. Sau đó nhóm đổi model chính sang DeepSeek (PR #60) và giữ Bedrock làm đường dự phòng. Phần gọi model vẫn đi qua một cổng chung nên tool, bộ lọc trả lời và vòng lặp công cụ không đổi.

## Quyết định

- Biến `LLM_PROVIDER` mặc định là `deepseek`, model là `deepseek-chat` (đổi bằng `DEEPSEEK_MODEL_ID`).
- Khi DeepSeek lỗi, hết thời gian chờ, hoặc `DEEPSEEK_API_KEY` để trống, backend tự chuyển sang Bedrock (Amazon Nova Pro, `apac.amazon.nova-pro-v1:0`). Đặt `LLM_PROVIDER=bedrock` thì chỉ dùng Bedrock.
- Khoá API đi qua tham số CloudFormation `DeepSeekApiKey` (`NoEcho`), truyền lúc deploy, không nằm trong repo, README hay log. Khoá chỉ ở backend, không bao giờ ở frontend (biến bắt đầu bằng `VITE_` bị nhúng vào trình duyệt).
- Mọi con số (số ngày đến lương, ngày hết tiền, tiền thiếu, tiền còn sau khi mua) do code tính trong các tool. Model chỉ chọn tool và diễn đạt lại, nên đổi model không làm đổi số.

Lý do chọn DeepSeek: chất lượng tiếng Việt.

## Kiểm chứng

- Sau khi deploy ngày 02/12/2026, trên stack thật: hỏi "còn mấy ngày nữa đến lương?" cho Minh 5/5 lần ra "10 ngày", cho Lan 3/3 lần ra "15 ngày". Số dư, ngày hết tiền, tổng thiếu khớp với dữ liệu mẫu.
- `can_afford`: mua 800.000đ với Minh, tiền thiếu tới lương là 3.206.071đ, đúng bằng 2.406.071đ + 800.000đ.
- Theo báo cáo của Loan, các kịch bản thật của `can_afford`, `split_bill`, `savings_challenge` đạt 10/10 và bài thử tên lời nhắc chứa lệnh không lừa được model (3/3).
- Đây là mẫu nhỏ. Mỗi lần đổi model hoặc sửa prompt cần chạy lại các kịch bản này.

## Hệ quả

- Nội dung chat và hồ sơ tài chính của người dùng được gửi tới API của DeepSeek, tức ra ngoài tài khoản AWS. Dữ liệu trong bản demo là dữ liệu mẫu, không phải người thật. Nếu dùng với người thật thì phải xem lại điểm này (điều khoản, nơi lưu dữ liệu, sự đồng ý của người dùng).
- Có thêm một dịch vụ ngoài làm chậm hoặc lỗi. Đường dự phòng Bedrock giữ cho app vẫn trả lời được.
- Role Lambda vẫn cho phép gọi Amazon Nova, giữ nguyên như ADR 0002.
