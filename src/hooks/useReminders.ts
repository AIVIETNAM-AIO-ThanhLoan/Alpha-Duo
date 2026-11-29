import { useCallback, useEffect, useState } from 'react';
import type { SeedPayment } from '../data/seed';
import { createReminder, deleteReminder, fetchReminders, updateReminder, type NewReminder } from '../services/reminderService';
import type { DataSource } from '../types';
import { pickReminders, type ReminderView } from '../utils/reminders';

interface RemindersState {
  /** Hôm nay (YYYY-MM-DD) theo dữ liệu nhắc */
  asOf: string;
  items: ReminderView[];
  source: DataSource;
}

/** Thay khoản `replaceKey` (nếu có) bằng `item`; khoản vừa thêm/sửa hiện cả khi hạn xa hơn 7 ngày. */
function put(state: RemindersState, replaceKey: string | null, item: SeedPayment, localOnly: boolean): RemindersState {
  const [view] = pickReminders([item], state.asOf, Infinity);
  const rest = state.items.filter((x) => x.key !== replaceKey);
  return { ...state, items: [...rest, { ...view, localOnly }].sort((a, b) => a.daysLeft - b.daysLeft) };
}

/** Thẻ nhắc khi mở app và bảng thêm/sửa/xoá lời nhắc của một tài khoản. */
export function useReminders(userId: string) {
  const [reminders, setReminders] = useState<RemindersState | null>(null);
  /** "Đã trả" chỉ ẩn trên máy trong phiên này: backend chưa có chức năng ghi trạng thái nhắc. */
  const [paid, setPaid] = useState<ReadonlySet<string>>(new Set());
  /** Bảng thêm/sửa: null là đóng, 'new' là thêm mới, còn lại là khoản đang sửa */
  const [sheet, setSheet] = useState<'new' | ReminderView | null>(null);
  const editing = sheet && sheet !== 'new' ? sheet : null;

  useEffect(() => {
    let cancelled = false;
    setReminders(null);
    setPaid(new Set());
    setSheet(null);
    fetchReminders(userId)
      .then((r) => !cancelled && setReminders({ asOf: r.asOf, items: pickReminders(r.items, r.asOf), source: r.source }))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [userId]);

  const markPaid = useCallback((key: string) => setPaid((s) => new Set(s).add(key)), []);

  const save = useCallback(
    async (input: NewReminder, requestId: string) => {
      const { name, amount, dueDate } = input;
      const { item, source } = editing
        ? await updateReminder(userId, editing.recurId, { name, amount, dueDate }, requestId)
        : await createReminder(userId, input, requestId);
      setReminders((r) => r && put(r, editing?.key ?? null, item, source !== 'api'));
      setSheet(null);
    },
    [userId, editing],
  );

  const remove = useCallback(
    async (requestId: string) => {
      if (!editing) return;
      await deleteReminder(userId, editing.recurId, requestId);
      setReminders((r) => r && { ...r, items: r.items.filter((x) => x.key !== editing.key) });
      setSheet(null);
    },
    [userId, editing],
  );

  return {
    /** null khi đang tải */
    data: reminders,
    paid,
    markPaid,
    sheetOpen: sheet !== null,
    editing,
    openNew: useCallback(() => setSheet('new'), []),
    openEdit: useCallback((reminder: ReminderView) => setSheet(reminder), []),
    closeSheet: useCallback(() => setSheet(null), []),
    save,
    remove,
  };
}
