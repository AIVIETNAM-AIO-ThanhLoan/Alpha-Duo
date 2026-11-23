import { getCategory, type CategoryId } from '../data/categories';
import type { Transaction } from '../types/models';
import { daysUntil, formatVND } from './format';

/** Giao dịch làm tiền đi ra (chi tiêu + chuyển khoản) */
export const isOutflow = (t: Transaction) => t.type === 'expense' || t.type === 'transfer';

/** Chỉ giao dịch đã hoàn tất mới ảnh hưởng số dư và thống kê. */
export const isCompleted = (t: Transaction) => t.status === 'completed';

/** Thay đổi số dư do các giao dịch đã hoàn tất. */
export function netChange(txs: Transaction[]) {
  return txs.filter(isCompleted).reduce((sum, t) => sum + (t.type === 'income' ? t.amount : -t.amount), 0);
}

export function isSameMonth(iso: string, now: Date) {
  const d = new Date(iso);
  return d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth();
}

/** Tổng tiền đã chi (chi tiêu + chuyển đi) trong tháng của `now`. */
export function spentInMonth(txs: Transaction[], now = new Date()) {
  return txs.filter((t) => isCompleted(t) && isOutflow(t) && isSameMonth(t.occurredAt, now)).reduce((s, t) => s + t.amount, 0);
}

/** Tổng chi theo danh mục, xếp giảm dần. */
export function spendingByCategory(txs: Transaction[]) {
  const map = new Map<CategoryId, number>();
  for (const t of txs) {
    if (!isCompleted(t) || !isOutflow(t)) continue;
    map.set(t.category, (map.get(t.category) ?? 0) + t.amount);
  }
  return [...map.entries()].map(([category, amount]) => ({ category, amount })).sort((a, b) => b.amount - a.amount);
}

export interface AccountStats {
  balance: number;
  spentThisMonth: number;
  /** % đã chi so với thu nhập tháng */
  spentPct: number;
  daysToPayday: number;
  /** Số tiền có thể chi mỗi ngày tới kỳ lương */
  perDay: number;
  topThisMonth: { category: CategoryId; amount: number }[];
}

export function getAccountStats(
  profile: { balance: number; payday: number; monthlyIncome: number },
  txs: Transaction[],
  now = new Date(),
): AccountStats {
  const spentThisMonth = spentInMonth(txs, now);
  const daysToPayday = daysUntil(profile.payday, now);
  return {
    balance: profile.balance,
    spentThisMonth,
    spentPct: profile.monthlyIncome ? Math.round((spentThisMonth / profile.monthlyIncome) * 100) : 0,
    daysToPayday,
    perDay: Math.max(0, Math.floor(profile.balance / Math.max(daysToPayday, 1) / 1000) * 1000),
    topThisMonth: spendingByCategory(txs.filter((t) => isSameMonth(t.occurredAt, now))).slice(0, 4),
  };
}

/** Điền chỗ trống {balance}, {spent}, ... trong câu trả lời mock. */
export function fillTemplate(text: string, s: AccountStats, unit = 'đ') {
  const money = (n: number) => (unit === 'đ' ? formatVND(n) : `${new Intl.NumberFormat('vi-VN').format(n)} ${unit}`);
  const topList = s.topThisMonth.length
    ? s.topThisMonth.map(({ category, amount }) => {
        const c = getCategory(category);
        return `- ${c.icon} **${c.label}:** ${money(amount)}`;
      }).join('\n')
    : '- Chưa có khoản chi nào';
  const values: Record<string, string> = {
    balance: money(s.balance),
    spent: money(s.spentThisMonth),
    spentPct: String(s.spentPct),
    days: String(s.daysToPayday),
    perDay: money(s.perDay),
    topList,
  };
  return text.replace(/\{(\w+)\}/g, (m, k: string) => values[k] ?? m);
}
