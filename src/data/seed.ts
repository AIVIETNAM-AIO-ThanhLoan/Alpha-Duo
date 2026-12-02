/**
 * Dữ liệu mẫu do bộ sinh Python tạo (scripts/seed/), dùng cho thẻ tóm tắt, biểu đồ dự báo
 * và câu trả lời mẫu khi chưa có backend.
 * Số liệu tính tới ngày `today` trong seed-expectations.json, không phải hôm nay.
 */
import seedItems from '../../scripts/seed-data.json';
import seedExpectations from '../../scripts/seed-expectations.json';
import type { CategoryId } from './categories';

export interface SeedRecurring {
  recurId: string;
  name: string;
  amount: number;
  cycle: 'monthly' | 'weekly';
  /** Chỉ có khi monthly: 1–31 */
  dueDay?: number;
  /** Chỉ có khi weekly: thứ Hai = 0 … Chủ nhật = 6 */
  dueWeekday?: number;
  active: boolean;
}

export interface SeedForecastInput {
  /** Ngày dữ liệu được tính (YYYY-MM-DD) */
  asOf: string;
  balance: number;
  dailyVariable: number;
  nextPayday: string;
  recurring: SeedRecurring[];
  /** Đáp án tham chiếu để đối chiếu */
  expected: { runOutDate: string | null; shortfallAtPayday: number };
}

export interface SeedPayment {
  recurId: string;
  name: string;
  /** YYYY-MM-DD */
  dueDate: string;
  amount: number;
  /** Chỉ có khi là tiền bạn bè nợ mình (đòi tiền); không có nghĩa là khoản phải trả. */
  kind?: 'collect';
}

/** Số liệu chuẩn của một tài khoản mẫu, cùng nguồn với backend (tool runway, recurring_expenses). */
export interface SeedStats {
  /** Ngày dữ liệu được tính (YYYY-MM-DD) */
  asOf: string;
  balance: number;
  spentThisMonth: number;
  payday: number;
  nextPayday: string;
  daysToPayday: number;
  runOutDate: string | null;
  /** Hết tiền trước lương bao nhiêu ngày; null nếu đủ tiền */
  daysBeforePayday: number | null;
  /** Số dư cuối ngày lương, trước khi nhận lương; âm là thiếu */
  shortfallAtPayday: number;
  /** Chi theo danh mục từ ngày 1 tới asOf, giảm dần */
  topThisMonth: { category: CategoryId; amount: number }[];
  /** Khoản cố định trong 7 ngày tới, tính từ ngày mai */
  upcoming: SeedPayment[];
}

interface SeedItem {
  PK: string;
  entityType: string;
  [key: string]: unknown;
}

interface SeedExpectation {
  balance: number;
  dailyVariable: number;
  nextPayday: string;
  runOutDate: string | null;
  shortfallAtPayday: number;
  upcoming: SeedPayment[];
  questions: { question: string; answer: { spentThisMonth?: number } }[];
}

const items = seedItems as SeedItem[];
const expectations = seedExpectations as { today: string; users: Record<string, SeedExpectation> };

const DAY_MS = 86_400_000;
const daysBetween = (from: string, to: string) => Math.round((Date.parse(to) - Date.parse(from)) / DAY_MS);

/** null nếu tài khoản không có trong dữ liệu mẫu. */
export function getSeedForecastInput(userId: string): SeedForecastInput | null {
  const e = expectations.users[userId];
  if (!e) return null;
  const recurring = items
    .filter((i) => i.PK === `USER#${userId}` && i.entityType === 'RECUR')
    .map((i) => i as unknown as SeedRecurring);
  return {
    asOf: expectations.today,
    balance: e.balance,
    dailyVariable: e.dailyVariable,
    nextPayday: e.nextPayday,
    recurring,
    expected: { runOutDate: e.runOutDate, shortfallAtPayday: e.shortfallAtPayday },
  };
}

function spendingByCategory(userId: string, asOf: string) {
  const totals = new Map<CategoryId, number>();
  for (const i of items) {
    if (i.PK !== `USER#${userId}` || i.entityType !== 'TX' || i.type !== 'expense') continue;
    const day = String(i.occurredAt).slice(0, 10);
    if (day.slice(0, 7) !== asOf.slice(0, 7) || day > asOf) continue;
    const category = i.category as CategoryId;
    totals.set(category, (totals.get(category) ?? 0) + Number(i.amount));
  }
  return [...totals].map(([category, amount]) => ({ category, amount })).sort((a, b) => b.amount - a.amount);
}

/** null nếu tài khoản không có trong dữ liệu mẫu. */
export function getSeedStats(userId: string): SeedStats | null {
  const e = expectations.users[userId];
  const profile = items.find((i) => i.PK === `USER#${userId}` && i.entityType === 'PROFILE');
  if (!e || !profile) return null;
  const asOf = expectations.today;
  const spent = e.questions.find((q) => q.answer.spentThisMonth !== undefined)?.answer.spentThisMonth;
  return {
    asOf,
    balance: e.balance,
    spentThisMonth: spent ?? 0,
    payday: Number(profile.payday),
    nextPayday: e.nextPayday,
    daysToPayday: daysBetween(asOf, e.nextPayday),
    runOutDate: e.runOutDate,
    daysBeforePayday: e.runOutDate ? daysBetween(e.runOutDate, e.nextPayday) : null,
    shortfallAtPayday: e.shortfallAtPayday,
    topThisMonth: spendingByCategory(userId, asOf),
    upcoming: e.upcoming,
  };
}

/**
 * Cùng luật với `GET /reminders` của backend: quá hạn là REMIND pending có dueDate trước hôm nay,
 * sắp tới là khoản cố định từ ngày mai tới hết 7 ngày.
 */
export function getSeedReminders(userId: string): { asOf: string; items: SeedPayment[] } {
  const asOf = expectations.today;
  const mine = items.filter((i) => i.PK === `USER#${userId}`);
  const names = new Map(mine.filter((i) => i.entityType === 'RECUR').map((i) => [String(i.recurId), String(i.name)]));
  const overdue = mine
    .filter((i) => i.entityType === 'REMIND' && i.status === 'pending' && String(i.dueDate) < asOf)
    .map((i) => ({
      recurId: String(i.recurId),
      name: names.get(String(i.recurId)) ?? String(i.recurId),
      dueDate: String(i.dueDate),
      amount: Number(i.amount),
    }))
    .sort((a, b) => a.dueDate.localeCompare(b.dueDate));
  return { asOf, items: [...overdue, ...(expectations.users[userId]?.upcoming ?? [])] };
}

/** Chi không cố định trong ngày `asOf` của dữ liệu mẫu, giống backend (bỏ khoản cố định có recurId). */
export function getSeedSpentToday(userId: string): number {
  return items
    .filter(
      (i) =>
        i.PK === `USER#${userId}` &&
        i.entityType === 'TX' &&
        i.type === 'expense' &&
        !i.recurId &&
        String(i.occurredAt).slice(0, 10) === expectations.today,
    )
    .reduce((sum, i) => sum + Number(i.amount), 0);
}
