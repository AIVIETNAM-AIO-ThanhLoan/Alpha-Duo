/**
 * Gọi backend theo docs/api-contract.md.
 * - ApiUnavailableError: backend chưa chạy / không với tới → nơi gọi rơi về mock.
 * - ApiError: backend trả lỗi đúng dạng → hiện `message` (tiếng Việt) cho người dùng.
 */

export const API_URL = (import.meta.env.VITE_API_URL ?? '').trim().replace(/\/+$/, '');

const TIMEOUT_MS = 30_000;
/** Các mã HTTP coi như backend chưa sẵn sàng hoặc chưa có endpoint (khi body không đúng dạng lỗi của hợp đồng). */
const UNAVAILABLE_STATUS = new Set([404, 405, 502, 503, 504]);
const GENERIC_MESSAGE = 'Trợ lý đang gặp trục trặc, bạn thử lại sau ít phút nhé.';

export class ApiUnavailableError extends Error {}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

function contractError(body: unknown): { code: string; message: string } | null {
  if (typeof body !== 'object' || body === null || !('error' in body)) return null;
  const error = (body as { error: unknown }).error;
  if (typeof error !== 'object' || error === null) return null;
  const { code, message } = error as { code?: unknown; message?: unknown };
  return typeof code === 'string' && typeof message === 'string' ? { code, message } : null;
}

type RequestInit = { method: 'GET' | 'POST' | 'PATCH' | 'DELETE'; body?: unknown };

export async function apiRequest<T>(path: string, init: RequestInit, token?: string): Promise<T> {
  if (!API_URL) throw new ApiUnavailableError('Chưa cấu hình VITE_API_URL');

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: init.method,
      headers: {
        ...(init.body === undefined ? {} : { 'Content-Type': 'application/json' }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      signal: controller.signal,
    });
  } catch (err) {
    // Lỗi mạng, CORS chặn hoặc hết thời gian chờ
    throw new ApiUnavailableError(err instanceof Error ? err.message : 'Không kết nối được máy chủ');
  } finally {
    clearTimeout(timer);
  }

  const body: unknown = await res.json().catch(() => null);
  if (res.ok) return body as T;

  const error = contractError(body);
  if (error) throw new ApiError(res.status, error.code, error.message);
  if (UNAVAILABLE_STATUS.has(res.status)) throw new ApiUnavailableError(`HTTP ${res.status}`);
  throw new ApiError(res.status, 'INTERNAL', GENERIC_MESSAGE);
}

/** UUID v4. Không dùng crypto.randomUUID vì hàm này không có khi mở qua http://<IP-LAN>. */
export function newRequestId(): string {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const hex = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

// ---------- Phiên tối thiểu (docs/api-contract.md, mục "Phiên") ----------

/** Token theo tài khoản mẫu, chỉ giữ trong bộ nhớ: tải lại trang thì xin token mới. */
const tokens = new Map<string, Promise<string>>();

function sessionToken(userId: string, fresh = false): Promise<string> {
  const cached = tokens.get(userId);
  if (cached && !fresh) return cached;
  const pending = apiRequest<{ token: string }>('/session', { method: 'POST', body: { userId } }).then((s) => s.token);
  tokens.set(userId, pending);
  // Lỗi thì bỏ khỏi bộ nhớ, lần sau xin lại
  pending.catch(() => tokens.delete(userId));
  return pending;
}

/**
 * Gọi API thay cho một tài khoản: backend lấy người dùng từ token, không tin userId trong yêu cầu.
 * Token hết hạn (401) thì xin token mới và gửi lại một lần.
 */
export async function userRequest<T>(userId: string, path: string, init: RequestInit): Promise<T> {
  try {
    return await apiRequest<T>(path, init, await sessionToken(userId));
  } catch (err) {
    if (!(err instanceof ApiError && err.code === 'UNAUTHORIZED')) throw err;
    return apiRequest<T>(path, init, await sessionToken(userId, true));
  }
}
