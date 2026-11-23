/**
 * Sinh dữ liệu mẫu (giao dịch, hồ sơ) cho tài khoản demo.
 * Dữ liệu có seed cố định nên mỗi lần chạy đều ra cùng một bộ giao dịch;
 * ngày tháng được tính lùi từ `now` để luôn nằm trong 6 tuần gần nhất.
 */
import type { DemoAccount } from '../types';
import type { Contact, Transaction, TransactionStatus, TransactionType, UserProfile } from '../types/models';
import { spendingByCategory, isOutflow, isCompleted, netChange } from '../utils/finance';
import { seededRandom } from '../utils/random';
import type { CategoryId } from './categories';

export const SEED_WINDOW_DAYS = 42;

export interface TxTemplate {
  category: CategoryId;
  merchants: string[];
  min: number;
  max: number;
  weight: number;
  note?: string;
  type?: Extract<TransactionType, 'income' | 'expense'>;
}

export interface FixedTx {
  /** Số ngày trước hôm nay (1–41) */
  daysAgo: number;
  hour: number;
  type: TransactionType;
  amount: number;
  category: CategoryId;
  contactId?: string;
  merchant?: string;
  note?: string;
  status?: TransactionStatus;
}

export interface AccountSeed {
  ui: Omit<DemoAccount, 'profile' | 'contacts' | 'transactions'>;
  /** Số dư 6 tuần trước – số dư hiện tại = số này + biến động của giao dịch */
  openingBalance: number;
  profile: Omit<UserProfile, 'balance' | 'spendingHabits' | 'moodUpdatedAt'>;
  activeHours: [number, number];
  /** Nguồn thu nhập nhận vào ngày `payday` */
  income: { merchant: string; note: string; contactId?: string };
  contacts: Contact[];
  fixed: FixedTx[];
  templates: TxTemplate[];
  /** Số giao dịch ngẫu nhiên sinh thêm */
  randomCount: number;
}

function atDaysAgo(now: Date, daysAgo: number, hour: number, minute: number) {
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() - daysAgo, hour, minute);
  return d.toISOString();
}

export function buildAccount(seed: AccountSeed, now = new Date()): DemoAccount {
  const rng = seededRandom(seed.ui.userId);
  const drafts: Omit<Transaction, 'txId'>[] = [];
  const base = { source: 'seed' as const, status: 'completed' as const };

  // 1. Thu nhập vào ngày nhận lương/trợ cấp
  for (let d = 1; d < SEED_WINDOW_DAYS; d++) {
    const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() - d);
    if (day.getDate() === seed.profile.payday) {
      drafts.push({
        ...base,
        occurredAt: atDaysAgo(now, d, 8, 30),
        type: 'income',
        amount: seed.profile.monthlyIncome,
        category: 'income',
        ...seed.income,
      });
    }
  }

  // 2. Giao dịch cố định (tiền nhà, chuyển khoản cho người thân, ...)
  for (const f of seed.fixed) {
    const { daysAgo, hour, status, ...rest } = f;
    drafts.push({ ...base, ...rest, status: status ?? 'completed', occurredAt: atDaysAgo(now, daysAgo, hour, rng.int(0, 59)) });
  }

  // 3. Giao dịch ngẫu nhiên theo thói quen
  const [h0, h1] = seed.activeHours;
  for (let i = 0; i < seed.randomCount; i++) {
    const t = rng.pick(seed.templates, (x) => x.weight);
    drafts.push({
      ...base,
      occurredAt: atDaysAgo(now, rng.int(1, SEED_WINDOW_DAYS - 1), rng.int(h0, h1), rng.int(0, 59)),
      type: t.type ?? 'expense',
      amount: rng.money(t.min, t.max),
      category: t.category,
      merchant: rng.pick(t.merchants),
      ...(t.note ? { note: t.note } : {}),
    });
  }

  // Đánh mã theo thứ tự thời gian, rồi xếp mới → cũ
  const short = seed.ui.userId.replace(/^demo-/, '');
  const transactions: Transaction[] = drafts
    .sort((a, b) => a.occurredAt.localeCompare(b.occurredAt))
    .map(
      (t, i): Transaction => ({
        txId: `tx_${short}_${String(i + 1).padStart(3, '0')}`,
        occurredAt: t.occurredAt,
        type: t.type,
        amount: t.amount,
        category: t.category,
        ...(t.contactId ? { contactId: t.contactId } : {}),
        ...(t.merchant ? { merchant: t.merchant } : {}),
        ...(t.note ? { note: t.note } : {}),
        source: t.source,
        status: t.status,
      }),
    )
    .reverse();

  const expenses = transactions.filter((t) => isCompleted(t) && isOutflow(t));
  const totalOut = expenses.reduce((s, t) => s + t.amount, 0);

  const profile: UserProfile = {
    ...seed.profile,
    balance: seed.openingBalance + netChange(transactions),
    spendingHabits: {
      topCategories: spendingByCategory(transactions).slice(0, 3).map((c) => c.category),
      avgDailySpend: Math.round(totalOut / SEED_WINDOW_DAYS / 1000) * 1000,
      typicalMaxTx: Math.max(0, ...expenses.filter((t) => t.type === 'expense').map((t) => t.amount)),
      activeHours: seed.activeHours,
    },
    moodUpdatedAt: atDaysAgo(now, 1, 21, 0),
  };

  return { ...seed.ui, profile, contacts: seed.contacts, transactions };
}
