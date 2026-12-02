import type { SuggestedChallenge, SuggestedReminder } from '../types';

/** Bỏ qua gợi ý sai dạng thay vì làm hỏng cả câu trả lời. */
export function parseSuggestion(value: unknown): SuggestedReminder | undefined {
  if (typeof value !== 'object' || value === null) return undefined;
  const v = value as Record<string, unknown>;
  const ok =
    typeof v.name === 'string' &&
    Number.isInteger(v.amount) &&
    typeof v.dueDate === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(v.dueDate) &&
    (v.kind === 'pay' || v.kind === 'collect');
  return ok ? { name: v.name as string, amount: v.amount as number, dueDate: v.dueDate as string, kind: v.kind as SuggestedReminder['kind'] } : undefined;
}

const isWhole = (v: unknown): v is number => Number.isInteger(v);

/** Bản nháp thử thách sai dạng thì bỏ qua, không làm hỏng câu trả lời. */
export function parseChallengeDraft(value: unknown): SuggestedChallenge | undefined {
  if (typeof value !== 'object' || value === null) return undefined;
  const v = value as Record<string, unknown>;
  const { title, keyword, targetDays, dailyAmount, savedIfComplete } = v;
  if (typeof title !== 'string' || typeof keyword !== 'string') return undefined;
  const wholeOrNull = (v: unknown) => v === null || isWhole(v);
  if (!wholeOrNull(targetDays) || !isWhole(dailyAmount) || !wholeOrNull(savedIfComplete)) return undefined;
  return {
    title,
    keyword,
    targetDays: targetDays as number | null,
    dailyAmount,
    savedIfComplete: savedIfComplete as number | null,
  };
}
