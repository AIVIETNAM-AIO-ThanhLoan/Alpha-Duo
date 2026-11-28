import { getCategory, type CategoryId } from '../data/categories';
import type { Transaction } from '../types/models';
import type { SeedStats } from '../data/seed';
import { daysUntil, formatVND } from './format';
import { shortDate } from './forecast';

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
  daysToPayday: number;
}

/** Số liệu tự sinh, chỉ dùng khi tài khoản không có trong seed. */
export function getAccountStats(
  profile: { balance: number; payday: number },
  txs: Transaction[],
  now = new Date(),
): AccountStats {
  return {
    balance: profile.balance,
    spentThisMonth: spentInMonth(txs, now),
    daysToPayday: daysUntil(profile.payday, now),
  };
}

const TOP_CATEGORIES = 4;

/**
 * Điền chỗ trống trong câu trả lời mock bằng số chuẩn của seed:
 * {balance} {spent} {days} {payday} {topList} {leftover} {runOut} {daysBefore} {upcomingList} {upcomingTotal}.
 * Không tự suy ra số mới (ví dụ tiền được tiêu mỗi ngày), giống luật "số liệu chỉ lấy từ tool".
 */
export function fillReply(text: string, s: SeedStats, unit = 'đ') {
  const money = (n: number) => (unit === 'đ' ? formatVND(n) : `${new Intl.NumberFormat('vi-VN').format(n)} ${unit}`);
  const topList = s.topThisMonth.length
    ? s.topThisMonth
        .slice(0, TOP_CATEGORIES)
        .map(({ category, amount }) => {
          const c = getCategory(category);
          return `- ${c.icon} **${c.label}:** ${money(amount)}`;
        })
        .join('\n')
    : '- Chưa có khoản chi nào';
  const upcomingList = s.upcoming.length
    ? s.upcoming.map((p) => `- ${shortDate(p.dueDate)}: **${p.name}** ${money(p.amount)}`).join('\n')
    : '- Không có khoản nào';
  const values: Record<string, string> = {
    balance: money(s.balance),
    spent: money(s.spentThisMonth),
    days: String(s.daysToPayday),
    payday: shortDate(s.nextPayday),
    topList,
    leftover: money(Math.max(s.shortfallAtPayday, 0)),
    runOut: s.runOutDate ? shortDate(s.runOutDate) : '',
    daysBefore: String(s.daysBeforePayday ?? 0),
    upcomingList,
    upcomingTotal: money(s.upcoming.reduce((sum, p) => sum + p.amount, 0)),
  };
  return text.replace(/\{(\w+)\}/g, (m, k: string) => values[k] ?? m);
}
