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

export interface SpendingAllowance {
  /** Khoản cố định từ ngày mai tới hết ngày lương (đồng) */
  fixedBeforePayday: number;
  /** Mỗi ngày tiêu tối đa bao nhiêu để không hết tiền trước lương (đồng, làm tròn xuống); 0 nếu không đủ */
  safeDailySpend: number;
  /** Không tiêu gì vẫn thiếu bao nhiêu tới lương (đồng); 0 nếu đủ */
  shortEvenIfNoSpending: number;
}

/** Cùng công thức với backend (domain/forecast.py): (số dư − khoản cố định tới lương) ÷ số ngày tới lương. */
export function spendingAllowance(f: BalanceForecast): SpendingAllowance {
  const [today, ...rest] = f.points;
  const fixed = rest.reduce((sum, p) => sum + p.dueItems.reduce((s, d) => s + d.amount, 0), 0);
  const available = today.balance - fixed;
  const days = Math.max(rest.length, 1);
  return {
    fixedBeforePayday: fixed,
    safeDailySpend: available > 0 ? Math.floor(available / days) : 0,
    shortEvenIfNoSpending: available < 0 ? -available : 0,
  };
}

/** Câu ngắn về mức tiêu mỗi ngày; `danger` khi không tiêu gì cũng không đủ tới lương. */
export function describeAllowance(a: SpendingAllowance, money: (n: number) => string): { text: string; danger: boolean } {
  if (a.shortEvenIfNoSpending > 0) return { text: `Không tiêu gì vẫn thiếu ${money(a.shortEvenIfNoSpending)} tới lương`, danger: true };
  if (a.safeDailySpend === 0) return { text: 'Từ nay tới lương không nên tiêu thêm', danger: true };
  return { text: `Mỗi ngày tiêu tối đa ${money(a.safeDailySpend)} để đủ tới lương`, danger: false };
}

export interface TodayAllowance {
  /** Chi không cố định trong hôm nay (đồng) */
  spentToday: number;
  /** Mức tiêu mỗi ngày trừ số đã tiêu hôm nay, nhỏ nhất là 0 (đồng) */
  leftToday: number;
  /** Hôm nay tiêu vượt mức bao nhiêu (đồng); 0 nếu chưa vượt */
  overspentToday: number;
}

/** Cùng công thức với backend (domain/forecast.py, today_allowance). */
export function todayAllowance(safeDailySpend: number, spentToday: number): TodayAllowance {
  return {
    spentToday,
    leftToday: Math.max(safeDailySpend - spentToday, 0),
    overspentToday: Math.max(spentToday - safeDailySpend, 0),
  };
}

/** Một câu cho thẻ tóm tắt: còn được tiêu bao nhiêu hôm nay, hoặc đã tiêu vượt bao nhiêu (không bao giờ là số âm). */
export function describeToday(t: TodayAllowance, money: (n: number) => string): { text: string; danger: boolean } {
  if (t.overspentToday > 0) return { text: `Hôm nay đã tiêu vượt ${money(t.overspentToday)}`, danger: true };
  return { text: `Hôm nay còn được tiêu ${money(t.leftToday)}`, danger: t.leftToday === 0 };
}
