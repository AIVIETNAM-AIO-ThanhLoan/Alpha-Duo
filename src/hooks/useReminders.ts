import { useCallback, useEffect, useState } from 'react';
import type { SeedPayment } from '../data/seed';
import { createReminder, deleteReminder, fetchReminders, updateReminder, type NewReminder } from '../services/reminderService';
import type { DataSource, SuggestedReminder } from '../types';
import { pickReminders, type ReminderView } from '../utils/reminders';

interface RemindersState {
  /** Hôm nay (YYYY-MM-DD) theo dữ liệu nhắc */
  asOf: string;
  items: ReminderView[];
  source: DataSource;
}

/** Thay khoản `replaceKey` (nếu có) bằng `item`; khoản vừa thêm/sửa hiện cả khi hạn xa hơn 7 ngày. */
function put(state: RemindersState, replaceKey: string | null, item: SeedPayment): RemindersState {
  const [view] = pickReminders([item], state.asOf, Infinity);
  const rest = state.items.filter((x) => x.key !== replaceKey);
  return { ...state, items: [...rest, view].sort((a, b) => a.daysLeft - b.daysLeft) };
}

/**
 * Thẻ nhắc khi mở app và bảng thêm/sửa/xoá lời nhắc của một tài khoản.
 * `onChanged` chạy sau mỗi lần thêm, sửa, xoá thành công (để tải lại số dư dự báo).
 */
export function useReminders(userId: string, onChanged: () => void) {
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
      const item = editing
        ? await updateReminder(userId, editing.recurId, { name, amount, dueDate }, requestId)
        : await createReminder(userId, input, requestId);
      setReminders((r) => r && put(r, editing?.key ?? null, item));
      setSheet(null);
      onChanged();
    },
    [userId, editing, onChanged],
  );

  const remove = useCallback(
    async (requestId: string) => {
      if (!editing) return;
      await deleteReminder(userId, editing.recurId, requestId);
      setReminders((r) => r && { ...r, items: r.items.filter((x) => x.key !== editing.key) });
      setSheet(null);
      onChanged();
    },
    [userId, editing, onChanged],
  );

  /** Tạo lời nhắc từ gợi ý của trợ lý (người dùng đã bấm nút). Lỗi được ném ra cho thẻ gợi ý hiện. */
  const addSuggested = useCallback(
    async (s: SuggestedReminder, requestId: string) => {
      const item = await createReminder(userId, { ...s, repeat: 'none' }, requestId);
      setReminders((r) => r && put(r, `${item.recurId}#${item.dueDate}`, item));
      onChanged();
    },
    [userId, onChanged],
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
    addSuggested,
  };
}
