/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Địa chỉ API backend, ví dụ https://abc123.execute-api.ap-southeast-1.amazonaws.com. Để trống = dùng mock. */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
