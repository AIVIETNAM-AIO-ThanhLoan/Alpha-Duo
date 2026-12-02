/** Nhắc thanh toán khi mở app: `GET /users/{userId}/reminders`, rơi về dữ liệu mẫu khi chưa có backend. */
import { getSeedReminders, type SeedPayment } from '../data/seed';
import type { DataSource } from '../types';
import { API_URL, ApiError, ApiUnavailableError, userRequest } from './apiClient';

export interface RemindersResult {
  /** Ngày tính "hôm nay" (YYYY-MM-DD, giờ Việt Nam) */
  asOf: string;
  /** Khoản quá hạn rồi khoản sắp tới hạn */
  items: SeedPayment[];
  source: DataSource;
}

interface RemindersResponse {
  /** Datetime +07:00; chỉ lấy phần ngày */
  asOf: string;
  overdue: SeedPayment[];
  upcoming: SeedPayment[];
}

export async function fetchReminders(userId: string): Promise<RemindersResult> {
  try {
    const data = await userRequest<RemindersResponse>(userId, `/users/${encodeURIComponent(userId)}/reminders`, { method: 'GET' });
    return { asOf: data.asOf.slice(0, 10), items: [...data.overdue, ...data.upcoming], source: 'api' };
  } catch (err) {
    if (!(err instanceof ApiUnavailableError)) throw err;
    return { ...getSeedReminders(userId), source: 'mock' };
  }
}

export interface NewReminder {
  name: string;
  /** Đồng */
  amount: number;
  /** YYYY-MM-DD */
  dueDate: string;
  repeat: 'none' | 'monthly';
  /** `collect` = đòi tiền bạn bè: hiện trên thẻ nhắc, không trừ vào dự báo. Mặc định `pay`. */
  kind?: 'pay' | 'collect';
}

const SAVE_FAILED = 'Chưa lưu được vì không kết nối được máy chủ, bạn thử lại sau nhé.';

/**
 * Lỗi mạng khi ghi lời nhắc: có backend thì báo lỗi để người dùng thử lại (không giả vờ đã lưu);
 * chạy không có backend (dữ liệu thử) thì dùng kết quả trên máy.
 */
function offline<T>(err: unknown, local: T): T {
  if (!(err instanceof ApiUnavailableError)) throw err;
  if (API_URL) throw new ApiError(503, 'UNAVAILABLE', SAVE_FAILED);
  return local;
}

/** `POST /users/{userId}/reminders`. */
export async function createReminder(userId: string, input: NewReminder, requestId: string): Promise<SeedPayment> {
  try {
    return await userRequest<SeedPayment>(userId, `/users/${encodeURIComponent(userId)}/reminders`, {
      method: 'POST',
      body: { requestId, ...input },
    });
  } catch (err) {
    const { name, amount, dueDate, kind } = input;
    const local: SeedPayment = { recurId: `local-${requestId}`, name, amount, dueDate };
    return offline(err, kind === 'collect' ? { ...local, kind } : local);
  }
}

export type ReminderChange = Pick<NewReminder, 'name' | 'amount' | 'dueDate'>;

/** Khoản tạo trên máy (chạy không có backend) thì không gọi API khi sửa, xoá. */
const isLocal = (recurId: string) => recurId.startsWith('local-');
const reminderPath = (userId: string, recurId: string) =>
  `/users/${encodeURIComponent(userId)}/reminders/${encodeURIComponent(recurId)}`;

/** `PATCH /users/{userId}/reminders/{recurId}`. */
export async function updateReminder(userId: string, recurId: string, change: ReminderChange, requestId: string): Promise<SeedPayment> {
  const local: SeedPayment = { recurId, ...change };
  if (isLocal(recurId)) return local;
  try {
    return await userRequest<SeedPayment>(userId, reminderPath(userId, recurId), { method: 'PATCH', body: { requestId, ...change } });
  } catch (err) {
    return offline(err, local);
  }
}

/** `DELETE /users/{userId}/reminders/{recurId}`. */
export async function deleteReminder(userId: string, recurId: string, requestId: string): Promise<void> {
  if (isLocal(recurId)) return;
  try {
    await userRequest<unknown>(userId, reminderPath(userId, recurId), { method: 'DELETE', body: { requestId } });
  } catch (err) {
    offline(err, undefined);
  }
}
