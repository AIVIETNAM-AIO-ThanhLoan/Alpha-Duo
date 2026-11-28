/** Nhắc thanh toán khi mở app: `GET /users/{userId}/reminders`, rơi về dữ liệu mẫu khi chưa có backend. */
import { getSeedReminders, type SeedPayment } from '../data/seed';
import type { DataSource } from '../types';
import { ApiUnavailableError, apiRequest } from './apiClient';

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
    const data = await apiRequest<RemindersResponse>(`/users/${encodeURIComponent(userId)}/reminders`, { method: 'GET' });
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
}

export interface CreatedReminder {
  item: SeedPayment;
  source: DataSource;
}

/**
 * `POST /users/{userId}/reminders` (đề xuất, chờ Nhã). Chưa có backend thì trả về khoản
 * tạm trên máy để thẻ nhắc vẫn hiện; tải lại trang sẽ mất.
 */
export async function createReminder(userId: string, input: NewReminder, requestId: string): Promise<CreatedReminder> {
  try {
    const item = await apiRequest<SeedPayment>(`/users/${encodeURIComponent(userId)}/reminders`, {
      method: 'POST',
      body: { requestId, ...input },
    });
    return { item, source: 'api' };
  } catch (err) {
    if (!(err instanceof ApiUnavailableError)) throw err;
    const { name, amount, dueDate } = input;
    return { item: { recurId: `local-${requestId}`, name, amount, dueDate }, source: 'mock' };
  }
}
