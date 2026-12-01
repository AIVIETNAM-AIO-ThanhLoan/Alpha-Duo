import os

# app.main builds the app at import time, so settings must exist before any test imports it.
# These only build clients; tests never reach AWS (moto or fakes replace every call).
for key, value in {
    "ALLOWED_ORIGINS": "http://localhost:5173",
    "ENABLED_TOOLS": "runway,recurring_expenses",
    "TABLE_NAME": "ViBan",
    "BEDROCK_MODEL_ID": "test.model-id-v1",
    "BEDROCK_REGION": "ap-southeast-1",
    "AWS_DEFAULT_REGION": "ap-southeast-1",
}.items():
    os.environ.setdefault(key, value)

# Never let a test pick up real credentials from the machine: a call that escapes moto
# must fail on signing, not reach (and bill) a real account.
os.environ.update(
    {
        "AWS_ACCESS_KEY_ID": "testing",
        "AWS_SECRET_ACCESS_KEY": "testing",
        "AWS_SESSION_TOKEN": "testing",
        "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
        "AWS_CONFIG_FILE": os.devnull,
        # A real key in backend/.env must never reach a test (env vars win over .env).
        "DEEPSEEK_API_KEY": "",
    }
)
os.environ.pop("AWS_PROFILE", None)
