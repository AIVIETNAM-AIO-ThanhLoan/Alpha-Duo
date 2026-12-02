/** Thử thách giữ chuỗi (docs/api-contract.md mục 3d). Chưa có backend thì không có thử thách. */
import type { Challenge } from '../types';
import { ApiUnavailableError, apiRequest } from './apiClient';

const base = (userId: string) => `/users/${encodeURIComponent(userId)}/challenge`;

/** null: chưa có thử thách, hoặc đang chạy không có backend (tính năng này cần backend). */
export async function fetchChallenge(userId: string): Promise<Challenge | null> {
  try {
    const data = await apiRequest<{ challenge: Challenge | null }>(base(userId), { method: 'GET' });
    return data.challenge;
  } catch (err) {
    if (err instanceof ApiUnavailableError) return null;
    throw err;
  }
}

export interface NewChallenge {
  keyword: string;
  /** Bỏ trống: chuỗi không giới hạn ngày */
  targetDays?: number | null;
  /** Đồng. Bỏ trống: backend tự tính từ chi tiêu; không có thì lỗi AMOUNT_NEEDED */
  dailyAmount?: number | null;
}

export interface ChallengeSuggestion {
  keyword: string;
  /** Đồng mỗi ngày, do backend tính từ chi tiêu */
  dailyAmount: number;
}

export async function fetchSuggestions(userId: string): Promise<ChallengeSuggestion[]> {
  const data = await apiRequest<{ items: ChallengeSuggestion[] }>(`${base(userId)}/suggestions`, { method: 'GET' });
  return data.items;
}

export function startChallenge(userId: string, input: NewChallenge, requestId: string): Promise<Challenge> {
  return apiRequest<Challenge>(base(userId), { method: 'POST', body: { requestId, ...input } });
}

export interface Checkin {
  result: 'kept' | 'missed';
  rescue?: boolean;
  day?: 'today' | 'yesterday';
}

export function checkinChallenge(userId: string, input: Checkin, requestId: string): Promise<Challenge> {
  return apiRequest<Challenge>(`${base(userId)}/checkin`, { method: 'POST', body: { requestId, ...input } });
}

export async function stopChallenge(userId: string, requestId: string): Promise<void> {
  await apiRequest<unknown>(`${base(userId)}/stop`, { method: 'POST', body: { requestId } });
}
