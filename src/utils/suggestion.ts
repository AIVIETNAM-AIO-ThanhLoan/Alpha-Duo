import type { SuggestedReminder } from '../types';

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
