import type { Challenge, ChallengeDayResult } from '../types';

/** 45000 → "45k", 1200000 → "1,2tr": cho ô nhỏ dưới mỗi ngày. */
export function shortMoney(amount: number): string {
  if (amount >= 1_000_000) {
    const tr = Math.round(amount / 100_000) / 10;
    return `${String(tr).replace('.', ',')}tr`;
  }
  if (amount >= 1_000) return `${Math.round(amount / 1_000)}k`;
  return `${amount}đ`;
}

/** Lửa sáng (hồng) khi hôm nay đã giữ được; xám khi chưa ghi nhận hoặc đã lỡ. */
export function flameLit(c: Pick<Challenge, 'todayStatus' | 'phase'>): boolean {
  return c.phase === 'completed' || c.todayStatus === 'kept';
}

export const DAY_SYMBOL: Record<ChallengeDayResult, string> = {
  kept: '🔥',
  rescued: '🛟',
  missed: '✕',
  pending: '',
  upcoming: '',
};

/** Cách gọi người dùng lấy từ hồ sơ ("con - cô" → "cô"), mặc định "bạn". */
export function addressee(addressing: string | undefined): string {
  const you = addressing?.split('-')[1]?.trim();
  return you || 'bạn';
}

/** "28/11" từ "2026-11-28". */
export const dayMonth = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
