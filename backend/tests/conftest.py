import os

# app.main builds the app at import time, so settings must exist before any test imports it.
os.environ.setdefault("ALLOWED_ORIGINS", "http://localhost:5173")
