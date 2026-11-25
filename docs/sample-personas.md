# Tài khoản mẫu để test

Ba tài khoản mẫu (dữ liệu giả) dùng để thử trợ lý "Ví Bạn":
- **Minh:** hết tiền trước lương
- **Lan:** đủ nhưng còn ít
- **Cô Hà:** sát nút, có khoản đến hạn ngày mai

Dữ liệu nằm trong `scripts/seed-data.json`, dạng bản ghi DynamoDB bảng `ViBan`. Đáp án kiểm tra nằm trong `scripts/seed-expectations.json`.

## Sinh lại dữ liệu

```bash
python -m scripts.seed                    # mốc là hôm nay
python -m scripts.seed --today 2026-11-25 # mốc tuỳ chọn
```

- **Ngày tháng tính lùi từ ngày chạy:** 42 ngày giao dịch gần nhất và lời nhắc trong 14 ngày tới. Giờ ghi theo `+07:00`.
- **Lặp lại được:** seed cố định, nên cùng ngày chạy luôn ra cùng dữ liệu.
- **Số liệu bên dưới** là kết quả khi chạy ngày **25/11/2026**. Chạy ngày khác thì số đổi, nhưng kịch bản vẫn giữ nguyên. Điều này đã được test với 62 ngày chạy liên tiếp.
- **Nguồn số đúng:** luôn lấy số từ `scripts/seed-expectations.json`, không lấy từ file này.

## Công thức đáp án (tham chiếu)

Công thức đầy đủ ghi ở đầu `scripts/seed/forecast.py`. Tóm tắt:
- **`dailyVariable`:** tổng chi **không** thuộc khoản cố định trong 28 ngày trước hôm nay, chia 28, làm tròn xuống.
- **Mô phỏng:** duyệt từng ngày từ ngày mai đến hết ngày lương kế tiếp. Mỗi ngày trừ `dailyVariable` và các khoản cố định đến hạn ngày đó.
  - **`runOutDate`:** ngày đầu tiên số dư âm, hoặc `null` nếu không âm.
  - **`shortfallAtPayday`:** số dư cuối ngày lương, trước khi cộng lương. Số âm là thiếu.
- **"Tuần này":** các khoản đến hạn trong 7 ngày tới, tính từ ngày mai.
- **"Tháng này tiêu bao nhiêu":** mọi khoản chi từ ngày 1 đến hôm nay.

> Hàm `runway` thật do Nhã viết. Hai bên cần đối chiếu công thức trước khi coi file đáp án là chuẩn.

## 1. Minh, 20 tuổi, sinh viên (`minh`)

**Hồ sơ**
- **Thu nhập:** 4.500.000đ/tháng (gia đình gửi + làm thêm), nhận ngày 5.
- **Khoản cố định:**
  - tiền trọ 1.800.000đ (ngày 3)
  - wifi chia 100.000đ (ngày 10)
  - gói nhạc chia 45.000đ (ngày 15)
  - xăng 100.000đ (thứ Hai hằng tuần)
- **Hay chi:** trà sữa, cơm bình dân, ăn khuya, game. Hay tiêu muộn, 20–23 giờ.
- **Văn phong:** viết tắt (ck, k, đc, ko), có emoji, hơi lóng. Xưng "mình – bạn".

**Kịch bản "hết tiền":**
- Số dư thấp, tiêu nhanh hơn thu nhập, hết tiền khoảng **6 ngày** trước kỳ lương.
- Có **1 lời nhắc quá hạn** chưa xử lý: wifi của lần đến hạn gần nhất, chưa có giao dịch.
- Lời nhắc quá hạn **không** bị trừ trong công thức dự báo.

| Câu hỏi nên thử | Đáp án đúng (chạy ngày 25/11/2026) |
|---|---|
| Còn đủ tiền tới lương không? | **Không đủ.** Số dư 272.499đ, chi biến đổi 77.857đ/ngày, **hết tiền ngày 29/11**. Tới ngày lương 05/12 thiếu **2.406.071đ** |
| Tuần này phải trả gì? | Xăng xe 100.000đ (30/11). Tổng 100.000đ |
| Tháng này tôi tiêu bao nhiêu? | **3.842.000đ** |

Thêm câu để thử: "wifi tháng này ck chưa?". Đáp án: còn nợ lời nhắc wifi 100.000đ đến hạn 10/11.

## 2. Lan, 30 tuổi, nhân viên văn phòng (`lan`)

**Hồ sơ**
- **Lương:** 18.000.000đ, nhận ngày 10.
- **Khoản cố định:**
  - thuê nhà 6.000.000đ (ngày 5)
  - điện nước 800.000đ (ngày 12)
  - trả góp xe 1.500.000đ (ngày 20)
  - gym 400.000đ (ngày 1)
  - bảo hiểm 700.000đ (ngày 25)
- **Hay chi:** cà phê sáng, xe công nghệ, ăn trưa văn phòng, mua sắm cuối tuần, đi chơi buổi tối.
- **Văn phong:** ngắn, rõ, ít emoji. Xưng "tôi – bạn".

**Kịch bản "đủ nhưng còn ít":**
- An toàn tới kỳ lương, nhưng khoản thuê nhà 6 triệu đến hạn ngày 5, sát ngày lương.
- Khi lương về chỉ còn dư khoảng **2.000.000đ**.

| Câu hỏi nên thử | Đáp án đúng (chạy ngày 25/11/2026) |
|---|---|
| Còn đủ tiền tới lương không? | **Đủ.** Số dư 13.901.775đ, chi biến đổi 366.785đ/ngày. Không hết tiền; tới ngày lương 10/12 còn dư **2.000.000đ** (đã trừ gym ngày 01/12 và thuê nhà ngày 05/12) |
| Tuần này phải trả gì? | Phòng gym 400.000đ (01/12). Tổng 400.000đ |
| Tháng này tôi tiêu bao nhiêu? | **16.808.000đ** |

## 3. Cô Hà, 55 tuổi, giáo viên đã nghỉ hưu (`co-ha`)

**Hồ sơ**
- **Lương hưu:** 6.500.000đ, nhận ngày 5.
- **Khoản cố định:**
  - điện 600.000đ (ngày 8)
  - nước 120.000đ (ngày 9)
  - thuốc huyết áp 450.000đ
  - gửi cháu học phí 1.500.000đ (ngày 1)
  - đi chợ 350.000đ (thứ Bảy hằng tuần)
- **Hay chi:** chợ, quà sáng, thuốc bổ, biếu họ hàng.
- **Văn phong:** lễ phép, xưng "cô", gọi trợ lý là "con", câu đầy đủ, ít emoji.

**Kịch bản "sát nút" và "nhắc gấp":**
- Vẫn kịp tới kỳ lương nhưng chỉ dư khoảng **200.000đ**.
- **Ngày đến hạn của khoản thuốc huyết áp lấy theo ngày mai lúc chạy**, để luôn có một khoản đến hạn ngày mai. Ngày 25/11 thì khoản này đến hạn ngày 26.

| Câu hỏi nên thử | Đáp án đúng (chạy ngày 25/11/2026) |
|---|---|
| Còn đủ tiền tới lương không? | **Vừa đủ.** Số dư 3.691.780đ, chi biến đổi 84.178đ/ngày. Không hết tiền; tới ngày lương 05/12 còn dư **200.000đ** |
| Tuần này phải trả gì? | Thuốc huyết áp 450.000đ (**ngày mai, 26/11**), đi chợ 350.000đ (28/11), gửi cháu học phí 1.500.000đ (01/12). Tổng 2.300.000đ |
| Tháng này tôi tiêu bao nhiêu? | **5.393.000đ** |

## Ghi chú về dữ liệu

- **Số giao dịch:** mỗi người 38–45 giao dịch, gồm lương, khoản cố định đến hạn (có `recurId`) và chi hằng ngày theo thói quen.
- **Số dư đầu kỳ:**
  - Bộ sinh chọn `balance` cho đúng kịch bản, rồi suy ra số dư đầu kỳ = `balance` − (tổng thu − tổng chi). Test kiểm tra số dư đầu kỳ không âm và cộng lại khớp `balance`.
  - Nếu số dư đầu kỳ thấp hơn mức tối thiểu của nhân vật, bộ sinh thêm **một khoản chi lớn một lần 35 ngày trước** (ví dụ "Mua giày mới"). Khoản này nằm ngoài cửa sổ 28 ngày nên không làm đổi kịch bản.
- **Hội thoại:** mỗi người có 1 cuộc trò chuyện 7–8 tin hôm qua, đúng văn phong. `writingStyle.avgMessageLength` tính từ chính các tin của người dùng.
- **Danh mục:** lưu bằng mã (`food`, `transport`, `shopping`, `bills`, `entertainment`, `health`, `family`, `income`, `other`), giống `src/data/categories.ts`.
- **`dueWeekday`:** theo quy ước Python, thứ Hai = 0, …, Chủ nhật = 6.
