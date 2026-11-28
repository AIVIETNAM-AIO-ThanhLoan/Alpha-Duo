/**
 * Dãy số dư dự báo từng ngày, cùng công thức với scripts/seed/forecast.py:
 * từ ngày mai tới hết ngày lương, mỗi ngày trừ dailyVariable và các khoản cố định đến hạn.
 * Khoản đến hạn đúng ngày `asOf` coi như đã trả. Ngày tính theo lịch, không theo múi giờ máy.
 */
import type { SeedForecastInput, SeedRecurring } from '../data/seed';
import { formatVND } from './format';

export interface ForecastPoint {
  /** YYYY-MM-DD */
  date: string;
  /** Số dư cuối ngày (đồng); điểm đầu là số dư hiện tại */
  balance: number;
  /** Các khoản cố định trừ trong ngày */
  dueItems: { name: string; amount: number }[];
}

export interface BalanceForecast {
  points: ForecastPoint[];
  runOutDate: string | null;
  /** Số dư cuối ngày lương, trước khi cộng lương (âm = thiếu) */
  shortfallAtPayday: number;
}

const DAY_MS = 86_400_000;

function parseDate(iso: string): number {
  const [y, m, d] = iso.split('-').map(Number);
  return Date.UTC(y, m - 1, d);
}

function toIso(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10);
}

function isDue(r: SeedRecurring, ms: number): boolean {
  if (!r.active) return false;
  const day = new Date(ms);
  if (r.cycle === 'weekly') return (day.getUTCDay() + 6) % 7 === r.dueWeekday;
  const lastDay = new Date(Date.UTC(day.getUTCFullYear(), day.getUTCMonth() + 1, 0)).getUTCDate();
  return day.getUTCDate() === Math.min(r.dueDay ?? 0, lastDay);
}

export function projectBalance(input: SeedForecastInput): BalanceForecast {
  const start = parseDate(input.asOf);
  const end = parseDate(input.nextPayday);
  const points: ForecastPoint[] = [{ date: input.asOf, balance: input.balance, dueItems: [] }];
  let balance = input.balance;
  let runOutDate: string | null = null;
  for (let ms = start + DAY_MS; ms <= end; ms += DAY_MS) {
    const dueItems = input.recurring.filter((r) => isDue(r, ms)).map(({ name, amount }) => ({ name, amount }));
    balance -= input.dailyVariable + dueItems.reduce((sum, d) => sum + d.amount, 0);
    const date = toIso(ms);
    if (balance < 0 && runOutDate === null) runOutDate = date;
    points.push({ date, balance, dueItems });
  }
  return { points, runOutDate, shortfallAtPayday: balance };
}

/** "29/11" từ "2026-11-29" */
export const shortDate = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;

const daysBetween = (from: string, to: string) => Math.round((parseDate(to) - parseDate(from)) / DAY_MS);

/** Câu tóm tắt dự báo dùng chung cho thẻ và biểu đồ. */
export function describeForecast(f: BalanceForecast): { text: string; short: string; danger: boolean } {
  const payday = f.points[f.points.length - 1].date;
  if (f.runOutDate) {
    const days = daysBetween(f.runOutDate, payday);
    return {
      text: `Dự báo hết tiền ngày ${shortDate(f.runOutDate)}, trước lương ${days} ngày`,
      short: `Hết tiền ${shortDate(f.runOutDate)} · trước lương ${days} ngày`,
      danger: true,
    };
  }
  return {
    text: `Tới ngày lương ${shortDate(payday)} còn dư ${formatVND(f.shortfallAtPayday)}`,
    short: `Đủ tới lương ${shortDate(payday)} · dư ${formatVND(f.shortfallAtPayday)}`,
    danger: false,
  };
}
