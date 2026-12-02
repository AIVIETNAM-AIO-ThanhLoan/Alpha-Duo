/** Số liệu thẻ tóm tắt: `GET /users/{userId}/summary`, rơi về dữ liệu mẫu ở máy khi chưa có backend. */
import { getAccount } from '../data/personas';
import { getSeedStats } from '../data/seed';
import type { AccountSummary, DataSource } from '../types';
import { getAccountStats } from '../utils/finance';
import { ApiUnavailableError, userRequest } from './apiClient';

export interface SummaryResult {
  summary: AccountSummary;
  source: DataSource;
}

export async function fetchSummary(userId: string): Promise<SummaryResult> {
  try {
    const summary = await userRequest<AccountSummary>(userId, `/users/${encodeURIComponent(userId)}/summary`, { method: 'GET' });
    return { summary, source: 'api' };
  } catch (err) {
    if (!(err instanceof ApiUnavailableError)) throw err;
    return { summary: localSummary(userId), source: 'mock' };
  }
}

/** Ưu tiên số chuẩn trong seed (cùng nguồn với backend), để thẻ khớp biểu đồ và câu trả lời. */
function localSummary(userId: string): AccountSummary {
  const seed = getSeedStats(userId);
  if (seed) {
    const { balance, spentThisMonth, payday, nextPayday, daysToPayday } = seed;
    return { balance, spentThisMonth, payday, nextPayday, daysToPayday };
  }
  const { profile, transactions } = getAccount(userId);
  const stats = getAccountStats(profile, transactions);
  const next = new Date();
  next.setDate(next.getDate() + stats.daysToPayday);
  return {
    balance: stats.balance,
    spentThisMonth: stats.spentThisMonth,
    payday: profile.payday,
    nextPayday: next.toLocaleDateString('sv-SE'),
    daysToPayday: stats.daysToPayday,
  };
}
