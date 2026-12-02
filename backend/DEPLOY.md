# Deploy backend Ví Bạn lên AWS

Hướng dẫn chạy tay cho người deploy (Nhã). File này **không chứa khoá hay bí mật nào**; mọi chỗ `<...>` là giá trị bạn tự điền. Không dán khoá AWS vào file, chat hay commit.

Hạ tầng nằm trong `template.yaml` ở gốc repo: một bảng DynamoDB `ViBan` (5/5 provisioned), một Lambda (Python 3.12, x86_64) và một HTTP API. Không có tài nguyên chạy 24/7 tốn tiền.

## 1. Môi trường: AWS CloudShell ở Singapore (đường chính)

Đã thử chạy được trọn vẹn. CloudShell có sẵn mọi thứ cần:

| Có sẵn trong CloudShell | Phiên bản đã thấy | Dùng để |
|---|---|---|
| AWS CLI v2 | có sẵn | lấy ARN, xem log, kiểm tra tài khoản |
| AWS SAM CLI | 1.166.2 | build và deploy `template.yaml` |
| Docker | 25 | `sam build --use-container` (build đúng cho Lambda x86_64, Python 3.12; CloudShell cũng là x86_64 nên không cần giả lập CPU) |
| Python | 3.13 | nạp dữ liệu mẫu (`tools.load_seed`) |

**Region:** chỉ dùng **`ap-southeast-1` (Singapore)**. Ở Sydney (`ap-southeast-2`) và Tokyo (`ap-northeast-1`), CloudShell bị **SCP** của tổ chức chặn. Mở console, chọn region Singapore ở góc phải **trước khi** bấm biểu tượng CloudShell.

**Credentials:** CloudShell dùng quyền của IAM user đang đăng nhập console. **Không cần tạo Access key**, không chạy `aws configure`. Vẫn kiểm tra đúng tài khoản trước mọi lệnh deploy:

```bash
aws sts get-caller-identity      # đọc kỹ Account và Arn; sai tài khoản thì dừng
echo $AWS_REGION                 # phải là ap-southeast-1
```

### Nếu không dùng được CloudShell

- **Máy Windows:** cài AWS CLI v2 và SAM CLI bằng bộ cài MSI chính thức của AWS (hoặc `winget install Amazon.AWSCLI` / `winget install Amazon.SAM-CLI`), cài Docker Desktop và Python 3.12, rồi mở terminal mới. Bộ cài MSI có chữ ký số, thường không bị Windows Smart App Control chặn. Không tắt Smart App Control chỉ để deploy.
- **WSL2 (Ubuntu):** khi Smart App Control chặn file `.exe`/DLL trên Windows (đã gặp với `.venv`). Cài AWS CLI v2, Docker và SAM CLI trong Ubuntu.
- **`pip install aws-sam-cli`** trong một venv riêng: cách cuối cùng, dễ bị Smart App Control chặn trên Windows.
- Ngoài CloudShell thì cần credentials của chính bạn (IAM Identity Center `aws configure sso`, hoặc access key), đặt `AWS_PROFILE` và `AWS_REGION=ap-southeast-1`, rồi chạy `aws sts get-caller-identity` như trên.

## 2. Đưa mã nguồn lên CloudShell và build sạch

`CodeUri` của Lambda là `backend/`. Thư mục `backend/` trên máy dev có `.venv` (rất nặng, chứa file Windows), nên **không nén thư mục làm việc**. Tạo zip sạch từ `origin/main` bằng `git archive` (chỉ lấy file đã commit, không có `.venv`, `.aws-sam` hay cache):

```bash
# Trên máy dev, ở gốc repo
git fetch origin
git archive --format=zip -o viban-src.zip origin/main
```

Trên CloudShell:
1. **Actions → Upload file**, chọn `viban-src.zip`. File lên thư mục home.
2. Giải nén và build:

```bash
rm -rf ~/viban && mkdir ~/viban && unzip -q ~/viban-src.zip -d ~/viban && cd ~/viban
sam validate --lint              # template hợp lệ, không cảnh báo nghiêm trọng
sam build --use-container        # build trong container Lambda x86_64, Python 3.12
```

Xem kích thước gói trước khi deploy (giới hạn của Lambda: 250 MB khi đã giải nén):

```bash
du -sh .aws-sam/build/ApiFunction
ls .aws-sam/build/ApiFunction    # phải có app/, tools/, boto3/, fastapi/..., KHÔNG có .venv/
```

Gói hợp lý cỡ vài chục MB (phần lớn là `boto3`/`botocore`). Nếu thấy `.venv` hoặc hàng trăm MB thì dừng, tạo lại zip.

Thư mục home của CloudShell có dung lượng giới hạn: sau khi deploy xong có thể xoá `~/viban-src.zip` và `.aws-sam/`.

Ngoài CloudShell thì build từ một worktree sạch thay cho zip: `git worktree add ../Alpha-Duo-deploy origin/main`, chạy hai lệnh `sam` ở trên trong đó, xong thì `git worktree remove ../Alpha-Duo-deploy`.

## 3. Deploy

Lần đầu dùng chế độ hỏi từng bước (trong `~/viban`):

```bash
sam deploy --guided
```

SAM hỏi tên stack (ví dụ `viban-backend`), region (`ap-southeast-1`), rồi từng tham số:

| Tham số | Điền gì | Ghi chú |
|---|---|---|
| `AllowedOrigins` | `https://main.<id>.amplifyapp.com,http://localhost:5173` | Đúng địa chỉ giao diện, cách nhau bằng dấu phẩy, không có `/` cuối. **Không dùng `*`** (backend từ chối khi khởi động) |
| `TableName` | `ViBan` (mặc định) | Đổi tên nếu muốn chạy song song một stack thử |
| `ExecutionRoleArn` | `arn:aws:iam::<ACCOUNT_ID>:role/hackathon-bedrock-lambda` | Role có sẵn cho Lambda, không có mặc định. Lý do ở mục 3.2 |
| `BedrockModelId` | `apac.amazon.nova-pro-v1:0` (mặc định) | Nova Pro, model dự phòng khi DeepSeek lỗi (mục 3.0), hoặc model chính khi `LlmProvider=bedrock`. Dự phòng rẻ hơn: Nova Lite (mục 3.1). Không ghi cứng trong code |
| `BedrockRegion` | `ap-southeast-1` (mặc định) | Region gọi Bedrock |
| `BedrockMaxTokens` | `800` (mặc định) | Số token đầu ra tối đa mỗi lần gọi model |
| `LlmProvider` | `deepseek` (mặc định) | Model trả lời chat. `deepseek` tự quay về Bedrock khi DeepSeek lỗi/chậm hoặc khi key trống; `bedrock` = chỉ dùng Bedrock. Mục 3.0 |
| `DeepSeekApiKey` | key DeepSeek (gõ ẩn) | `NoEcho`. **Không** ghi vào repo, `samconfig.toml`, chat hay log. Mục 3.0 |
| `DeepSeekModelId` | `deepseek-chat` (mặc định) | Không dùng `deepseek-reasoner`: chậm, dễ vượt hạn 22 giây |
| `EnabledTools` | `runway,recurring_expenses,can_afford,split_bill,savings_challenge,spending_breakdown` (mặc định) | Tên tool cách nhau bằng dấu phẩy. Stack cũ hoặc `samconfig.toml` có ghi giá trị cũ thì phải truyền lại tham số này, đổi mặc định không tự áp vào stack đã có |
| `DemoToday` | `2026-11-25` với dữ liệu mẫu hiện tại | Phải trùng ngày sinh dữ liệu mẫu, xem mục 3.3. Trống = ngày thật theo giờ Việt Nam |

Các câu hỏi khác của `--guided`:
- *Confirm changes before deploy*: `y`. Đọc danh sách thay đổi trước khi đồng ý.
- *Allow SAM CLI IAM role creation*: template không tạo role nào (dùng `ExecutionRoleArn`). Nếu SAM vẫn hỏi, trả lời `y` cũng không tạo role mới.
- *ApiFunction has no authentication. Is this okay?*: `y`. Giai đoạn này chưa có đăng nhập; đã có CORS, giới hạn tần suất và chống chạy trùng.
- *Save arguments to configuration file*: `y`. SAM tạo `samconfig.toml` trong `~/viban`. File có account ID và ARN của tài khoản: **không commit** (đã có trong `.gitignore`).

Những lần sau (sau khi tải zip mới) chỉ cần `sam build --use-container && sam deploy`. `samconfig.toml` nằm trong `~/viban`, nên trước khi xoá thư mục đó để giải nén bản mới, chép nó ra ngoài rồi chép lại.

### 3.0. DeepSeek là model chính, Bedrock dự phòng

- Lambda gọi `https://api.deepseek.com` qua internet. Lambda không nằm trong VPC nên ra internet được, không cần NAT. Không cần thêm quyền IAM nào; role có sẵn vẫn dùng cho Bedrock (dự phòng) và DynamoDB.
- Mỗi lần gọi DeepSeek chờ tối đa 10 giây (`DEEPSEEK_TIMEOUT_SECONDS`). Lỗi hoặc quá giờ thì gọi Bedrock (`BedrockModelId`) cho lần đó, rồi bỏ qua DeepSeek 60 giây. Log: `llm_fallback from=deepseek to=bedrock`, và `llm_provider name=...` ở mỗi lần gọi.
- Key DeepSeek chỉ nằm ở biến môi trường Lambda `DEEPSEEK_API_KEY` (truyền qua tham số `NoEcho`). Ai xem được cấu hình Lambda trong console thì thấy key: chấp nhận được cho hackathon. Muốn chặt hơn thì dùng SSM SecureString, nhưng role có sẵn phải có `ssm:GetParameter` mà user deploy không sửa được role.
- **Mỗi lần `sam deploy` phải truyền lại key**, nếu không CloudFormation dùng mặc định rỗng và app lặng lẽ chạy chỉ bằng Bedrock (log có `DEEPSEEK_API_KEY is empty`). Cách gõ key không để lại trong lịch sử shell:

```bash
read -rs DEEPSEEK_API_KEY   # dán key rồi Enter, không hiện ra màn hình
sam deploy --parameter-overrides DeepSeekApiKey="$DEEPSEEK_API_KEY" LlmProvider=deepseek <các tham số khác như mục 3.3>
unset DEEPSEEK_API_KEY
```

- Kiểm tra sau deploy: gửi `POST /chat` (mục 4), rồi xem log có `llm_provider name=deepseek`. Nếu thấy `llm_fallback ... reason=DeepSeekHttpError` kèm `deepseek_error status=401` thì key sai; `status=402` là tài khoản DeepSeek hết tiền.
- Dữ liệu gửi cho model (prompt, hồ sơ, số liệu tool) đi ra máy chủ DeepSeek, ngoài AWS. Với dữ liệu mẫu thì ổn; nếu slide/báo cáo ghi "dữ liệu chỉ nằm trong AWS" thì phải sửa.
- Chạy thử trên máy trước khi deploy: đặt `DEEPSEEK_API_KEY=...` trong `backend/.env` (git đã bỏ qua `.env`), rồi `python -m tools.run_scenarios --provider deepseek --input-price 0.28 --output-price 0.42 --spend`. Tra giá hiện tại trên trang giá DeepSeek.

### 3.1. Model đã thử (từ `ap-southeast-1`, tài khoản dự án)

| Model / ID | Kết quả |
|---|---|
| `deepseek-chat` (DeepSeek) | **Model chính** từ PR #60 (mục 3.0, ADR 0008). Thử tay ngày 02/12/2026 trên stack thật: hỏi "còn mấy ngày nữa đến lương?" Minh 5/5 lần "10 ngày", Lan 3/3 lần "15 ngày"; tiền thiếu của Minh 2.406.071đ; `can_afford` mua 800.000đ thì thiếu 3.206.071đ. Mẫu nhỏ, chưa phải kiểm chứng đầy đủ |
| `apac.amazon.nova-pro-v1:0` (Nova Pro) | **Dự phòng** khi DeepSeek lỗi (trước PR #60 là model chính). Các số đo dưới đây là của Nova Pro. Theo docs/quan-ly-chi-phi.md của nhóm, Nova Pro cho kết quả chính xác hơn Nova Lite trong các lượt thử. Trước khi thêm label vào tool runway: thử tay ngày 30/11, 3/5 lần đúng số ngày tới lương (2 lần đọc nhầm ngày lương 05/12 thành 5 ngày). Sau khi thêm label (tool runway 2.1.0): thử tay ngày 30/11 trên stack thật, Minh 5/5 lần đúng '10 ngày', Lan 3/3 lần đúng '15 ngày'. Mẫu nhỏ, chưa phải kiểm chứng đầy đủ nên vẫn cần chạy lại các câu hỏi về số liệu với đúng model sẽ demo. |
| `apac.amazon.nova-lite-v1:0` (Nova Lite) | **Dự phòng rẻ hơn.** Từng chép sai số tiền khi thử, chỉ dùng khi cần tiết kiệm hoặc Nova Pro không gọi được |
| `global.anthropic.claude-sonnet-4-6` | Gọi thành công bằng user của bạn, nhưng role của Lambda **không có quyền Claude**, nên không dùng được trên bản deploy |
| Claude Haiku 5.5, Claude Sonnet 5, Claude Sonnet 5.5 | Báo *not available for this account* |
| Claude Haiku 4.5 | Thiếu quyền AWS Marketplace |
| Claude Sonnet 4.5 | Ở trạng thái Legacy, không dùng |

**Vì sao không dùng Claude:** Lambda chạy bằng role có sẵn `hackathon-bedrock-lambda`, role này chỉ cho gọi `amazon.nova-*`, và user deploy không có quyền tạo role khác (mục 3.2).

**Chuyển sang Nova Lite khi cần:** chạy lệnh `sam deploy --parameter-overrides` ở mục 3.3 với `BedrockModelId=apac.amazon.nova-lite-v1:0`, không phải sửa code hay build lại. Quay về thì deploy lại với `apac.amazon.nova-pro-v1:0`.

**Stack đã deploy từ trước** giữ giá trị `BedrockModelId` cũ: đổi mặc định trong `template.yaml` không tự đổi model của stack đó. Nếu `samconfig.toml` có ghi `BedrockModelId`, sửa luôn ở đó để lần `sam deploy` sau không quay lại model cũ.

Code gọi Bedrock bằng Converse API, nên đổi model chỉ cần đổi `BedrockModelId`. Đã chỉnh để chạy được với Nova:
- Schema tool gửi lên chỉ còn `type`, `properties`, `required` ở cấp ngoài cùng (Nova chỉ nhận ba khoá này). Tham số lạ vẫn bị Pydantic chặn trước khi chạy tool.
- Không dùng `cachePoint` hay tham số riêng của Claude; chỉ gửi `system`, `messages`, `toolConfig`, `maxTokens`.
- Giọng và việc gọi tool khác nhau giữa các model. **Khi đổi model hoặc prompt, chạy lại bộ tình huống thử với đúng model sẽ demo** (mục 7, `tools.run_scenarios`).

### 3.2. Vì sao dùng role có sẵn (`ExecutionRoleArn`)

- User deploy của dự án **không có quyền `iam:CreateRole`**, nên `sam deploy` không tạo được role cho Lambda như bản template trước. Template giờ nhận một role có sẵn qua `ExecutionRoleArn`.
- Tài khoản có sẵn role `hackathon-bedrock-lambda` (tin cậy `lambda.amazonaws.com`) với quyền:
  - DynamoDB trên **mọi bảng** trong tài khoản;
  - ghi log CloudWatch;
  - Bedrock chỉ cho model `amazon.nova-*`, **không có Claude**.
- Hệ quả về an toàn: role rộng hơn mức app cần. Bản trước chỉ cho `GetItem`, `Query`, `PutItem`, `UpdateItem` trên đúng bảng `ViBan` và chỉ đúng model đã chọn; giờ quyền tối thiểu cho từng tool chỉ còn được đảm bảo **trong code**: mỗi tool chỉ nhận port chỉ đọc, gắn với một người dùng. Khi có quyền tạo role, nên quay lại khối `Policies` cũ (xem lịch sử `template.yaml`).
- App gọi Nova Pro qua inference profile `apac.amazon.nova-pro-v1:0` (ARN có dạng `arn:aws:bedrock:<region>:<ACCOUNT_ID>:inference-profile/apac.amazon.nova-pro-v1:0`). Sau mỗi lần deploy hoặc đổi model, thử `POST /chat` (mục 4):
  - Nếu log có `bedrock_error code=AccessDeniedException`, role chưa cho phép profile này.
  - Khi đó thử deploy lại với `BedrockModelId=amazon.nova-pro-v1:0` (gọi thẳng foundation model), sau khi kiểm tra model có ở `ap-southeast-1`: `aws bedrock list-foundation-models --region ap-southeast-1 --by-provider amazon`.
  - Nếu vẫn bị từ chối, cần người quản trị tài khoản thêm quyền cho role.

### 3.3. Giá trị dùng cho dự án

`<ACCOUNT_ID>` là số tài khoản 12 chữ số trong `aws sts get-caller-identity`; **không ghi số thật vào repo**.

| Tham số | Giá trị |
|---|---|
| `ExecutionRoleArn` | `arn:aws:iam::<ACCOUNT_ID>:role/hackathon-bedrock-lambda` |
| `BedrockModelId` | `apac.amazon.nova-pro-v1:0` (dự phòng: `apac.amazon.nova-lite-v1:0`) |
| `BedrockRegion` | `ap-southeast-1` |
| `DemoToday` | `2026-11-25` (khi dùng dữ liệu mẫu hiện tại) |

Deploy lại mà không qua `--guided` (giữ nguyên các tham số khác trong `samconfig.toml`):

```bash
read -rs DEEPSEEK_API_KEY
sam deploy --parameter-overrides \
  ExecutionRoleArn=arn:aws:iam::<ACCOUNT_ID>:role/hackathon-bedrock-lambda \
  LlmProvider=deepseek \
  DeepSeekApiKey="$DEEPSEEK_API_KEY" \
  BedrockModelId=apac.amazon.nova-pro-v1:0 \
  BedrockRegion=ap-southeast-1 \
  DemoToday=2026-11-25
```

Nếu `samconfig.toml` từ lần deploy trước còn `BedrockModelArns`, xoá dòng đó: template không còn tham số này.

Lưu ý: khi có `--parameter-overrides`, hãy kiểm tra `AllowedOrigins` vẫn đúng trong bảng thay đổi mà SAM in ra trước khi đồng ý.

**Chọn `DemoToday` cho khớp dữ liệu mẫu**

Dữ liệu mẫu tính lùi từ ngày sinh dữ liệu. File hiện tại được sinh cho **25/11/2026**:
- `scripts/seed-expectations.json` có `"today": "2026-11-25"`.
- Giao dịch trong `scripts/seed-data.json` kéo dài từ 15/10 tới 25/11.
- Lời nhắc từ 10/11 (khoản wifi quá hạn của Minh) tới 09/12 (14 ngày sau 25/11).

Đọc lại ngày này trước mỗi lần deploy (Loan có thể đã sinh lại dữ liệu):

```bash
python3 -c "import json; print(json.load(open('scripts/seed-expectations.json'))['today'])"
```

- Demo bằng dữ liệu đang có: đặt `DemoToday` = ngày in ra (hiện là `2026-11-25`). Câu trả lời sẽ khớp đáp án trong `docs/sample-personas.md`, ví dụ Minh hết tiền 29/11, thiếu 2.406.071đ.
- Nhờ Loan sinh lại dữ liệu đúng ngày demo (`python -m scripts.seed --today <ngày demo>`): để `DemoToday` trống nếu demo đúng ngày đó, hoặc đặt bằng ngày đó.
- Để trống mà dữ liệu cũ: "hôm nay" trôi theo ngày thật, số liệu lệch khỏi đáp án (ví dụ ngày hết tiền của Minh đã qua).
- `DemoToday` chỉ cố định "hôm nay" cho các phép tính (`runway`, `recurring_expenses`, `/summary`, `/reminders`). Giờ ghi tin nhắn, cửa sổ giới hạn tần suất và `asOf` vẫn dùng giờ thật.
- Nạp lại dữ liệu sau khi Loan sinh lại (mục 4), rồi deploy lại nếu đổi `DemoToday`.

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

**Nạp dữ liệu mẫu** (bằng quyền của bạn trong CloudShell, không qua Lambda). Số liệu mẫu tính lùi từ ngày sinh dữ liệu, nên `DemoToday` phải khớp với dữ liệu nạp vào (mục 3.3). Nếu Loan sinh lại dữ liệu thì tạo zip mới trước khi nạp.

CloudShell có Python 3.13, còn `pyproject.toml` chỉ nhận 3.12 (cho Lambda). Vì vậy cài bằng `requirements.txt`, **không** dùng `pip install -e .`:

```bash
cd ~/viban/backend
python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt
.venv/bin/python -m tools.load_seed --region ap-southeast-1 --table <TableName>
# Wrote 177 items to ViBan: {...}
```

Script kiểm tra mọi bản ghi trước khi ghi; file lỗi thì không ghi gì. Chạy lại sẽ ghi đè đúng các khoá cũ. `.venv` này chỉ nằm trên CloudShell, không lọt vào gói Lambda đã build ở mục 2.

**Thử `POST /chat` với Minh** (mỗi lần gọi tốn tiền Bedrock, chỉ thử vài lần). `requestId` phải là UUID v4 mới cho mỗi tin:

```bash
curl -s -X POST https://<api-id>.execute-api.ap-southeast-1.amazonaws.com/chat \
  -H "Content-Type: application/json" \
  -d "{\"userId\":\"minh\",\"conversationId\":null,\"message\":\"Còn đủ tiền tới lương không?\",\"requestId\":\"$(python3 -c 'import uuid;print(uuid.uuid4())')\"}"
```

Kết quả đúng: `200` với `reply` nhắc ngày hết tiền và số tiền thiếu của Minh, cùng `conversationId` mới. Nếu ra `{"error":{"code":"INTERNAL",...}}`, xem log ở mục 5. Trên PowerShell (ngoài CloudShell) dùng `curl.exe` và tạo mã bằng `[guid]::NewGuid().ToString()`.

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
- **Tiền chủ yếu nằm ở model.** DeepSeek là model chính, tính tiền theo tài khoản DeepSeek, ngoài AWS (mục 3.0). Bedrock chỉ tốn khi dự phòng; Nova Pro đắt hơn Nova Lite. Tra giá hiện tại của model đang dùng trên trang giá DeepSeek hoặc Bedrock và dùng đúng giá đó cho `tools.run_scenarios`. Các lớp đã giới hạn trong code: 10 tin/phút và 200 tin/ngày mỗi người, tối đa 3 vòng gọi tool mỗi tin, `BedrockMaxTokens` = 800, hạn chót 22 giây mỗi yêu cầu, API Gateway 5 yêu cầu/giây. Muốn chặt hơn thì giảm `BedrockMaxTokens` hoặc tắt bớt tool qua `EnabledTools`.
- Hạn mức (quota) Bedrock của tài khoản xem trong **Service Quotas**; giảm quota không phải lúc nào cũng làm được, nên dựa vào Budgets và các giới hạn trên.
- **Scenario runner** (`python -m tools.run_scenarios`) gọi Bedrock thật (có tuỳ chọn `--provider deepseek` để gọi DeepSeek):
  - Mặc định chỉ chạy thử, không gửi gì. Chỉ gửi khi có `--spend`.
  - Luôn truyền giá đúng của model đang dùng (`--input-price`, `--output-price`, USD cho 1 triệu token) và giữ `--cap` (mặc định 1$).
  - Không đặt lệnh này vào CI, cron hay script tự chạy.
- DynamoDB 5/5 provisioned nằm trong mức miễn phí; Lambda và HTTP API tính theo lượt gọi, không tốn khi không có ai dùng.
- Xong buổi demo mà không dùng nữa thì xoá stack (mục 6).
