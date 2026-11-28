# Deploy backend Ví Bạn lên AWS

Hướng dẫn chạy tay cho người deploy (Nhã). File này **không chứa khoá hay bí mật nào**; mọi chỗ `<...>` là giá trị bạn tự điền. Không dán khoá AWS vào file, chat hay commit.

Hạ tầng nằm trong `template.yaml` ở gốc repo: một bảng DynamoDB `ViBan` (5/5 provisioned), một Lambda (Python 3.12, arm64) và một HTTP API. Không có tài nguyên chạy 24/7 tốn tiền.

## 1. Điều kiện cần

| Công cụ | Dùng để | Kiểm tra |
|---|---|---|
| AWS CLI v2 | gọi AWS, lấy ARN, xem log | `aws --version` |
| AWS SAM CLI | build và deploy `template.yaml` | `sam --version` |
| Docker Desktop (đang chạy) | `sam build --use-container` build đúng cho Lambda arm64 | `docker info` |
| Python 3.12 | nạp dữ liệu mẫu (`tools.load_seed`) | `py -3.12 --version` |
| Git | tạo bản build sạch bằng worktree | `git --version` |

**Cài trên Windows**
- AWS CLI: bộ cài MSI chính thức của AWS, hoặc `winget install Amazon.AWSCLI`.
- SAM CLI: bộ cài MSI chính thức của AWS, hoặc `winget install Amazon.SAM-CLI`.
- Mở terminal **mới** sau khi cài để PATH có hiệu lực.

**Nếu Windows Smart App Control chặn** (đã gặp với file `.exe` và DLL trong `.venv`):
- Bộ cài MSI của AWS có chữ ký số, thường không bị chặn. Ưu tiên MSI hơn `pip install aws-sam-cli`.
- Nếu vẫn bị chặn, chạy toàn bộ các bước trong **WSL2 (Ubuntu)** hoặc trong **AWS CloudShell** (trình duyệt, đã có sẵn AWS CLI; kiểm tra lại CloudShell có SAM CLI và có ở `ap-southeast-1` không trước khi dựa vào).
- Không tắt Smart App Control chỉ để deploy.

**Region và credentials**
- Region dùng cho dự án: `ap-southeast-1` (Singapore).
- Đăng nhập bằng IAM Identity Center hoặc access key của chính bạn, đặt profile, ví dụ:

  ```bash
  aws configure sso            # hoặc: aws configure --profile viban
  export AWS_PROFILE=viban     # PowerShell: $env:AWS_PROFILE = "viban"
  export AWS_REGION=ap-southeast-1
  ```
- Kiểm tra đang đứng đúng tài khoản trước **mọi** lệnh deploy:

  ```bash
  aws sts get-caller-identity
  ```
  Đọc kỹ `Account` và `Arn` trong kết quả. Sai tài khoản thì dừng.

## 2. Build sạch

`CodeUri` của Lambda là `backend/`. Thư mục `backend/` trên máy dev có `.venv` (rất nặng, chứa file Windows), nên **không build từ thư mục làm việc**. Build từ một worktree sạch của `main`:

```bash
git fetch origin
git worktree add ../Alpha-Duo-deploy origin/main     # bản checkout sạch, không có .venv
cd ../Alpha-Duo-deploy

sam validate --lint                                  # template hợp lệ, không cảnh báo nghiêm trọng
sam build --use-container                            # build trong container Lambda arm64
```

Xem kích thước gói trước khi deploy (giới hạn của Lambda: 250 MB khi đã giải nén):

```bash
du -sh .aws-sam/build/ApiFunction                    # Git Bash / WSL
ls .aws-sam/build/ApiFunction                        # phải có app/, tools/, boto3/, fastapi/..., KHÔNG có .venv/
```

PowerShell:

```powershell
"{0:N1} MB" -f ((Get-ChildItem .aws-sam/build/ApiFunction -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)
```

Gói hợp lý cỡ vài chục MB (phần lớn là `boto3`/`botocore`). Nếu thấy `.venv` hoặc hàng trăm MB thì dừng, kiểm tra lại worktree.

Xong việc thì xoá worktree: `cd ../Alpha-Duo && git worktree remove ../Alpha-Duo-deploy`.

## 3. Deploy

Lần đầu dùng chế độ hỏi từng bước:

```bash
sam deploy --guided
```

SAM hỏi tên stack (ví dụ `viban-backend`), region (`ap-southeast-1`), rồi từng tham số:

| Tham số | Điền gì | Ghi chú |
|---|---|---|
| `AllowedOrigins` | `https://main.<id>.amplifyapp.com,http://localhost:5173` | Đúng địa chỉ giao diện, cách nhau bằng dấu phẩy, không có `/` cuối. **Không dùng `*`** (backend từ chối khi khởi động) |
| `TableName` | `ViBan` (mặc định) | Đổi tên nếu muốn chạy song song một stack thử |
| `BedrockModelId` | ID model hoặc ID inference profile dùng cho Converse | Lấy như hướng dẫn bên dưới. Không ghi cứng trong code |
| `BedrockRegion` | `ap-southeast-1` (mặc định) | Region gọi Bedrock; có thể khác region của stack |
| `BedrockModelArns` | Danh sách ARN, cách nhau bằng dấu phẩy | Chỉ các ARN này được `bedrock:InvokeModel`. Xem bên dưới |
| `BedrockMaxTokens` | `800` (mặc định) | Số token đầu ra tối đa mỗi lần gọi model |
| `EnabledTools` | `runway,recurring_expenses` (mặc định) | Tên tool cách nhau bằng dấu phẩy |
| `DemoToday` | để trống (mặc định) | Trống = ngày thật theo giờ Việt Nam. Chỉ đặt `YYYY-MM-DD` khi cần cố định "hôm nay" cho buổi demo (xem mục 4) |

Các câu hỏi khác của `--guided`:
- *Confirm changes before deploy*: `y`. Đọc danh sách thay đổi trước khi đồng ý.
- *Allow SAM CLI IAM role creation*: `y` (tạo role cho Lambda với quyền đã khai báo trong template).
- *ApiFunction has no authentication. Is this okay?*: `y`. Giai đoạn này chưa có đăng nhập; đã có CORS, giới hạn tần suất và chống chạy trùng.
- *Save arguments to configuration file*: `y`. SAM tạo `samconfig.toml` ở thư mục đang đứng. **Không commit `samconfig.toml`**: file có account ID và ARN của tài khoản.

Những lần sau chỉ cần `sam build --use-container && sam deploy` (đọc lại `samconfig.toml`).

### Lấy `BedrockModelId` và `BedrockModelArns`

Bedrock có hai loại định danh:
- **Foundation model**: `arn:aws:bedrock:<region>::foundation-model/<model-id>` (không có account ID).
- **Inference profile** (định tuyến qua nhiều region): `arn:aws:bedrock:<region>:<account-id>:inference-profile/<profile-id>`.

Tìm model và profile có ở region:

```bash
aws bedrock list-foundation-models --region ap-southeast-1 \
  --by-provider anthropic --query "modelSummaries[].[modelId,modelName]" --output table
aws bedrock list-inference-profiles --region ap-southeast-1 \
  --query "inferenceProfileSummaries[].[inferenceProfileId,inferenceProfileName]" --output table
```

Nếu dùng inference profile, xem nó định tuyến tới những model nào:

```bash
aws bedrock get-inference-profile --region ap-southeast-1 \
  --inference-profile-identifier <profile-id> --query "[inferenceProfileArn, models[].modelArn]"
```

- `BedrockModelId` = `<profile-id>` (hoặc `<model-id>` nếu gọi thẳng foundation model).
- `BedrockModelArns` = ARN của profile **và** ARN foundation model ở **mọi region** trong danh sách `models`. Thiếu một region thì có lúc bị `AccessDeniedException` khi profile định tuyến sang đó.
- Gọi thẳng foundation model thì `BedrockModelArns` chỉ cần ARN của model đó.

Lần đầu một tài khoản gọi model của Anthropic có thể phải bật quyền truy cập model trong console Bedrock, hoặc cần quyền AWS Marketplace cho người gọi. Role của Lambda không có quyền Marketplace: nếu lần gọi đầu bị từ chối, thử gọi một lần bằng tài khoản quản trị của bạn trong console Bedrock (Playground) rồi thử lại.

## 4. Sau khi deploy

Lấy địa chỉ API và tên bảng từ Outputs:

```bash
aws cloudformation describe-stacks --stack-name viban-backend \
  --query "Stacks[0].Outputs" --output table
```

**Kiểm tra `/health`**

```bash
curl https://<api-id>.execute-api.ap-southeast-1.amazonaws.com/health
# {"status":"ok"}
```

Trong PowerShell dùng `curl.exe` (vì `curl` là bí danh của `Invoke-WebRequest`).

**Nạp dữ liệu mẫu** (bằng quyền AWS của bạn, không qua Lambda). Số liệu mẫu tính lùi từ ngày sinh dữ liệu: nên nhờ Loan sinh lại theo đúng ngày demo (`python -m scripts.seed --today <YYYY-MM-DD>` ở gốc repo), hoặc đặt `DemoToday` bằng ngày đã sinh dữ liệu.

```bash
cd backend
py -3.12 -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt   # Linux/WSL: .venv/bin/python
.venv/Scripts/python -m tools.load_seed --region ap-southeast-1 --table <TableName>
# Wrote 177 items to ViBan: {...}
```

Script kiểm tra mọi bản ghi trước khi ghi; file lỗi thì không ghi gì. Chạy lại sẽ ghi đè đúng các khoá cũ.

**Thử `POST /chat` với Minh** (mỗi lần gọi tốn tiền Bedrock, chỉ thử vài lần). `requestId` phải là UUID v4 mới cho mỗi tin:

```bash
curl -s -X POST https://<api-id>.execute-api.ap-southeast-1.amazonaws.com/chat \
  -H "Content-Type: application/json" \
  -d "{\"userId\":\"minh\",\"conversationId\":null,\"message\":\"Còn đủ tiền tới lương không?\",\"requestId\":\"$(python -c 'import uuid;print(uuid.uuid4())')\"}"
```

PowerShell: tạo mã bằng `[guid]::NewGuid().ToString()` rồi gửi bằng `curl.exe` hoặc `Invoke-RestMethod`.

Kết quả đúng: `200` với `reply` nhắc ngày hết tiền và số tiền thiếu của Minh, cùng `conversationId` mới. Nếu ra `{"error":{"code":"INTERNAL",...}}`, xem log ở mục 5.

**Nối giao diện**
1. Amplify → app → Hosting → Environment variables: đặt `VITE_API_URL` = `ApiUrl` (không có `/` cuối).
2. Bấm **Redeploy this version**: Vite chỉ đọc biến lúc build.
3. Mở app trên điện thoại; huy hiệu "Dữ liệu thử" phải biến mất.
4. `AllowedOrigins` phải chứa đúng địa chỉ Amplify; sai thì trình duyệt chặn CORS và app rơi về mock.

## 5. Xem log Lambda

```bash
sam logs --stack-name viban-backend --name ApiFunction --tail
# hoặc
aws logs tail /aws/lambda/<function-name> --follow --region ap-southeast-1
```

Log ghi tên tool, phiên bản, trạng thái, thời gian, số token mỗi vòng gọi model, mã lỗi Bedrock. **Không** có nội dung tin nhắn. Log giữ 14 ngày.

## 6. Xoá stack

```bash
sam delete --stack-name viban-backend
```

- Bảng `ViBan` có `DeletionPolicy: Delete`: **xoá stack là mất toàn bộ dữ liệu** (dữ liệu mẫu nạp lại được bằng mục 4).
- `sam deploy --guided` còn tạo một stack S3 riêng (`aws-sam-cli-managed-default`) để chứa gói build; xoá stack này riêng nếu không deploy nữa.

## 7. Chi phí (ngân sách 20$)

- **AWS Budgets**: đặt ngân sách tháng với cảnh báo email ở 10$ và 15$ trước khi deploy lần đầu.
- **Tiền chủ yếu nằm ở Bedrock.** Các lớp đã giới hạn trong code: 10 tin/phút và 200 tin/ngày mỗi người, tối đa 3 vòng gọi tool mỗi tin, `BedrockMaxTokens` = 800, hạn chót 22 giây mỗi yêu cầu, API Gateway 5 yêu cầu/giây. Muốn chặt hơn thì giảm `BedrockMaxTokens` hoặc tắt bớt tool qua `EnabledTools`.
- Hạn mức (quota) Bedrock của tài khoản xem trong **Service Quotas**; giảm quota không phải lúc nào cũng làm được, nên dựa vào Budgets và các giới hạn trên.
- **Scenario runner** (`python -m tools.run_scenarios`) gọi Bedrock thật:
  - Mặc định chỉ chạy thử, không gửi gì. Chỉ gửi khi có `--spend`.
  - Luôn truyền giá đúng của model (`--input-price`, `--output-price`, USD cho 1 triệu token) và giữ `--cap` (mặc định 1$).
  - Không đặt lệnh này vào CI, cron hay script tự chạy.
- DynamoDB 5/5 provisioned nằm trong mức miễn phí; Lambda và HTTP API tính theo lượt gọi, không tốn khi không có ai dùng.
- Xong buổi demo mà không dùng nữa thì xoá stack (mục 6).
