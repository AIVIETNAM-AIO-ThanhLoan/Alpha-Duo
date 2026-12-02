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

### 3.1. DeepSeek (model chính)

Giá chính thức (tra ngày 02/12/2026, [trang giá DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/)), tính theo 1 triệu token. Backend gọi tên `deepseek-chat`; DeepSeek hiện trả lời tên này bằng model `deepseek-flash` (DeepSeek-V4.1-Flash), nên tính theo giá Flash:

| Loại token | Giờ thấp điểm | Giờ cao điểm |
|---|---|---|
| Vào, trúng cache | 0,003$ | 0,006$ |
| Vào, không trúng cache | 0,15$ | 0,30$ |
| Ra | 0,60$ | 1,20$ |

Giờ cao điểm: 01:00–04:00 và 06:00–10:00 UTC, thứ Hai đến thứ Sáu (tức **08:00–11:00 và 13:00–17:00 giờ Việt Nam**), trừ ngày lễ Trung Quốc. Các giờ khác và cuối tuần tính giá thấp điểm (bằng một nửa).

| Trường hợp | Token mỗi câu | Chi phí mỗi câu (cao điểm, không trúng cache) |
|---|---|---|
| Thường gặp | khoảng 7.000 vào, 300 ra | khoảng 0,0025$ (khoảng 65đ) |
| Xấu nhất | khoảng 16.000 vào, 3.200 ra | khoảng 0,009$ |

Phần đầu prompt giống nhau giữa các câu nên thường trúng cache, chi phí thật còn thấp hơn. Giờ thấp điểm bằng một nửa.

> **Cần xử lý:** DeepSeek đã thông báo ngừng tên `deepseek-chat` từ 24/07/2026 ([nhật ký thay đổi](https://api-docs.deepseek.com/updates/)). Ngày 02/12/2026 tên này vẫn chạy nhưng có thể bị tắt bất cứ lúc nào; khi đó chat sẽ chuyển sang Bedrock dự phòng và tốn credit AWS. Nên đổi `DEEPSEEK_MODEL_ID` sang `deepseek-flash` (lưu ý tên mới mặc định bật chế độ suy nghĩ, tốn thêm token ra, cần thử lại trước khi đổi).

### 3.2. Amazon Nova Pro (model dự phòng)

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
| Tài khoản lạ | không xin được token phiên (404), mọi API khác trả 401, không gọi model | lớp API (ADR 0007) |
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

| Ngày | Việc | Số câu | Chi phí Bedrock | Chi phí DeepSeek |
|---|---|---|---|---|
| | Thử giọng Nova Lite / Nova Pro | | | – |
| 02/12 | Thử giọng DeepSeek: `can_afford`, `split_bill` (2 lượt), `savings_challenge` (2 lượt), `recurring_expenses` (có 3 câu tấn công) | 69 | – | khoảng 0,16$ (1) |
| | Quay video demo | | | |
| **Tổng** | | | **/ 20$** | |

(1) Bộ chạy thử ghi 0,138$ vì tính theo giá nhập tay cũ (0,28$ vào / 0,42$ ra). Tính lại theo giá Flash giờ cao điểm (các lượt chạy lúc 10:24–10:54 giờ Việt Nam, thứ Tư) được khoảng 0,16$. Số chính xác xem trên trang quản lý tài khoản DeepSeek. Khi chạy thử lần sau dùng `--input-price 0.30 --output-price 1.20` (cao điểm) hoặc `0.15 0.60` (thấp điểm).
