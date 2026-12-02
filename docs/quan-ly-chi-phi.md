# Quản lý ngân sách 20$

Nhóm có 20$ credit AWS, dành gần như toàn bộ cho Amazon Bedrock (model dự phòng); DeepSeek tính phí riêng, ngoài credit AWS. Mục tiêu: demo và thử nghiệm thoải mái mà không thể vô tình tiêu hết tiền. Nhóm làm ba lớp: **chọn kiến trúc không tốn tiền khi không dùng**, **chặn trong code**, và **cảnh báo bằng AWS Budgets**.

## 1. Kiến trúc không tốn tiền khi không dùng

Không có tài nguyên nào chạy 24/7 (không RDS, không NAT Gateway, không EC2).

| Dịch vụ | Cấu hình | Chi phí |
|---|---|---|
| Lambda (FastAPI + Mangum) | 512 MB, timeout 29 giây, chỉ chạy khi có yêu cầu | Nằm trong mức miễn phí |
| API Gateway (HTTP API) | Trả theo số yêu cầu | Không đáng kể |
| DynamoDB, bảng `ViBan` | Provisioned 5 RCU / 5 WCU; TTL tự xoá bản ghi chống trùng và bộ đếm tần suất | Nằm trong mức miễn phí vĩnh viễn |
| CloudWatch Logs | Giữ 14 ngày | Không đáng kể |
| Amplify Hosting | Build tĩnh, build lại khi gộp vào `main` | Nằm trong mức miễn phí |
| **Amazon Bedrock (Nova Pro)**, dự phòng | Trả theo token | Tốn credit AWS khi DeepSeek lỗi |
| **DeepSeek API**, model chính | Trả theo token, tính phí riêng | Không dùng credit AWS |

## 2. Chọn model theo chi phí và chất lượng

Nhóm thử giọng có chấm điểm trước khi chọn model (bộ thử: 3 hồ sơ mẫu, mỗi hồ sơ 10–11 câu, có chấm số liệu):

| Model | Kết quả | Ghi chú |
|---|---|---|
| Amazon Nova Lite | 2–3/11 | Rẻ nhất, nhưng chép sai số tiền |
| **Amazon Nova Pro** | Lan 10/11, Cô Hà 7/10, Minh 7/11 | Chính xác hơn Nova Lite; từng đọc nhầm số ngày tới lương (2/5 lần thử tay 30/11), đã giảm bằng nhãn câu dựng sẵn trong tool `runway` (5/5 và 3/3 lần thử sau khi sửa). Hiện là model dự phòng (xem ADR 0008) |

Lý do: số tiền sai là lỗi nghiêm trọng với trợ lý tài chính. Nova Pro đắt hơn nhưng mỗi câu vẫn chỉ vài trăm đồng. Không dùng model lớn hơn vì không cần cho bài toán này.

Cập nhật 02/12/2026: model chính đổi sang DeepSeek vì chất lượng tiếng Việt (xem ADR 0008), Nova Pro giữ làm dự phòng. Số tiền vẫn do code tính trong các tool nên đổi model không đổi số.

## 3. Ước tính chi phí

> Lưu ý: các ước tính dưới đây tính theo giá Amazon Nova Pro (model dự phòng). Chi phí DeepSeek (model chính) tính phí riêng và chưa được ước tính ở đây.

Giá tham khảo của Nova Pro (model dự phòng): khoảng 0,8$ / 1 triệu token vào và 3,2$ / 1 triệu token ra (vùng APAC có thể cao hơn một chút; xem trang giá Bedrock).

| Trường hợp | Token mỗi câu | Chi phí mỗi câu |
|---|---|---|
| Thường gặp (1 lần chọn tool + 1 lần trả lời) | khoảng 7.000 vào, 300 ra | khoảng 0,007$ (khoảng 180đ) |
| Xấu nhất (3 vòng gọi tool, câu trả lời dài tối đa) | khoảng 16.000 vào, 3.200 ra | khoảng 0,023$ |

| Việc | Số câu | Chi phí ước tính |
|---|---|---|
| Thử giọng (một lượt cả 3 hồ sơ) | khoảng 30 | khoảng 0,2$ |
| Quay video demo | khoảng 30 | khoảng 0,2$ |
| Người chấm dùng thử | vài trăm | 1–3$ |
| **20$ đủ cho** | **khoảng 2.500–3.000 câu thường** | |

## 4. Chặn trong code

Các giới hạn này chặn trước khi gọi model, nên không thể tiêu tiền vượt mức dù bị gọi liên tục:

| Giới hạn | Giá trị | Nằm ở |
|---|---|---|
| Tần suất theo người dùng | 10 câu / phút, 200 câu / ngày | `backend/app/application/limits.py` |
| Tần suất toàn API | 5 yêu cầu / giây, dồn tối đa 10 | `template.yaml` (API Gateway throttling) |
| Số vòng gọi tool mỗi câu | tối đa 3 | `backend/app/application/orchestrator.py` |
| Token đầu ra mỗi lần gọi model | tối đa 800 | `BEDROCK_MAX_TOKENS`, `DEEPSEEK_MAX_TOKENS` |
| Độ dài câu trả lời | tối đa 2.000 ký tự | `orchestrator.py` |
| Lịch sử hội thoại gửi kèm | 20 tin gần nhất | `backend/app/application/chat.py` |
| Gửi trùng (bấm lại, mạng chập chờn) | cùng `requestId` chỉ gọi model một lần | bản ghi `REQ#` trong DynamoDB |
| Tài khoản lạ | trả 404, không gọi model | lớp API |
| Test tự động | dùng AI giả, **không gọi model thật** | `backend/tests/` |

Trường hợp xấu nhất có thể xảy ra: cả 3 tài khoản mẫu bị gọi hết 200 câu/ngày với câu dài nhất, khoảng 600 × 0,023$ ≈ 14$/ngày. Vì vậy nhóm thêm lớp cảnh báo bên dưới để biết sớm và xử lý (giảm `PER_DAY` hoặc tắt tool bằng `ENABLED_TOOLS`).

## 5. Cảnh báo bằng AWS Budgets

Budget `viban-20usd`, hằng tháng, 20 USD, **không tính credit** (nếu tính, credit trừ hết chi phí và budget luôn thấy 0$). Gửi email khi:

- đã tiêu quá 10$ (50%);
- đã tiêu quá 15$ (75%);
- dự báo sẽ vượt 20$ trong tháng.

Budgets là cảnh báo, không tự tắt dịch vụ, và số liệu billing trễ vài giờ. Phần chặn thật nằm ở mục 4.

## 6. Chi phí thực tế

> Điền sau khi chạy xong thử nghiệm và quay video (xem Billing → Cost Explorer, lọc dịch vụ Amazon Bedrock; chi phí DeepSeek xem trên trang quản lý tài khoản DeepSeek).

| Ngày | Việc | Số câu | Chi phí Bedrock |
|---|---|---|---|
| | Thử giọng Nova Lite / Nova Pro | | |
| | Quay video demo | | |
| **Tổng** | | | **/ 20$** |
