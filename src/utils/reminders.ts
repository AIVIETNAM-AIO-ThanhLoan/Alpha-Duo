import type { SeedPayment } from '../data/seed';

/** Cùng khoảng với `upcoming` của tool recurring_expenses. */
export const REMINDER_WINDOW_DAYS = 7;

export type ReminderStatus = 'overdue' | 'today' | 'soon';

export interface ReminderView extends SeedPayment {
  /** Khoá duy nhất của một lần nhắc */
  key: string;
  status: ReminderStatus;
  /** Số ngày từ hôm nay tới hạn; âm là đã quá hạn */
  daysLeft: number;
  /** Người dùng thêm hoặc sửa khi chưa có backend: chỉ nằm trên máy trong phiên này */
  localOnly?: boolean;
}

const DAY_MS = 86_400_000;
const daysBetween = (from: string, to: string) => Math.round((Date.parse(to) - Date.parse(from)) / DAY_MS);

/** Khoản quá hạn (mọi ngày) và khoản tới hạn từ hôm nay tới 7 ngày sau; quá hạn lên đầu, rồi theo ngày. */
export function pickReminders(items: SeedPayment[], today: string, windowDays = REMINDER_WINDOW_DAYS): ReminderView[] {
  return items
    .map((p) => {
      const daysLeft = daysBetween(today, p.dueDate);
      const status: ReminderStatus = daysLeft < 0 ? 'overdue' : daysLeft === 0 ? 'today' : 'soon';
      return { ...p, key: `${p.recurId}#${p.dueDate}`, status, daysLeft };
    })
    .filter((r) => r.daysLeft <= windowDays)
    .sort((a, b) => a.daysLeft - b.daysLeft);
}

export function dueLabel(r: ReminderView): string {
  if (r.status === 'overdue') return `Quá hạn ${-r.daysLeft} ngày`;
  if (r.status === 'today') return 'Hôm nay';
  if (r.daysLeft === 1) return 'Ngày mai';
  return `Còn ${r.daysLeft} ngày`;
}
