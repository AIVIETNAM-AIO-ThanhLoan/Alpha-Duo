import { useEffect, useState, type FormEvent } from 'react';
import { ApiError, newRequestId } from '../services/apiClient';
import type { NewReminder } from '../services/reminderService';
import type { ReminderView } from '../utils/reminders';
import { CloseIcon } from './icons';

interface Props {
  open: boolean;
  /** Hôm nay (YYYY-MM-DD, giờ Việt Nam), lấy từ dữ liệu nhắc */
  today: string;
  /** Có thì bảng ở chế độ sửa: điền sẵn và có nút Xoá; không thì thêm mới */
  editing: ReminderView | null;
  onSave: (input: NewReminder, requestId: string) => Promise<void>;
  onDelete: (requestId: string) => Promise<void>;
  onClose: () => void;
}

const NAME_MAX = 60;
const AMOUNT_MIN = 1_000;
const AMOUNT_MAX = 1_000_000_000;
const vnd = new Intl.NumberFormat('vi-VN');

function addDays(day: string, n: number): string {
  const d = new Date(`${day}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** `keep`: ngày cũ của khoản đang sửa, giữ nguyên được dù đã qua. */
function validate(name: string, amount: number, dueDate: string, tomorrow: string, keep: string | null): string | null {
  if (!name.trim()) return 'Bạn đặt tên cho khoản này giúp mình nhé.';
  if (!amount) return 'Bạn nhập số tiền giúp mình nhé.';
  if (amount < AMOUNT_MIN) return `Số tiền tối thiểu là ${vnd.format(AMOUNT_MIN)}đ.`;
  if (amount > AMOUNT_MAX) return `Số tiền tối đa là ${vnd.format(AMOUNT_MAX)}đ.`;
  if (!dueDate) return 'Bạn chọn ngày đến hạn giúp mình nhé.';
  if (dueDate !== keep && dueDate < tomorrow) return 'Ngày đến hạn phải từ ngày mai trở đi.';
  return null;
}

/** Bảng trượt từ dưới lên để thêm, sửa hoặc xoá một khoản cần nhắc. */
export default function ReminderSheet({ open, today, editing, onSave, onDelete, onClose }: Props) {
  const [name, setName] = useState('');
  const [amount, setAmount] = useState(0);
  const [dueDate, setDueDate] = useState('');
  const [monthly, setMonthly] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  // Giữ nguyên khi bấm Lưu lại sau lỗi, để backend không tạo trùng
  const [requestId, setRequestId] = useState('');

  useEffect(() => {
    if (!open) return;
    setName(editing?.name ?? '');
    setAmount(editing?.amount ?? 0);
    setDueDate(editing?.dueDate ?? addDays(today, 1));
    setMonthly(false);
    setError(null);
    setSaving(false);
    setConfirmDelete(false);
    setRequestId(newRequestId());
  }, [open, today, editing]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  // Khoản đã quá hạn vẫn sửa được tên, số tiền mà giữ ngày cũ
  // Thẻ nhắc chỉ có khoản quá hạn và khoản từ ngày mai (giống backend), nên khoản mới phải từ ngày mai.
  // Khoản đang sửa vẫn giữ được ngày cũ, kể cả đã quá hạn.
  const tomorrow = addDays(today, 1);
  const earliest = editing && editing.dueDate < tomorrow ? editing.dueDate : tomorrow;
  const title = editing ? 'Sửa lời nhắc' : 'Thêm lời nhắc';

  const remove = async () => {
    if (saving) return;
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onDelete(requestId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Chưa xoá được, bạn thử lại sau nhé.');
      setSaving(false);
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (saving) return;
    const problem = validate(name, amount, dueDate, tomorrow, editing?.dueDate ?? null);
    if (problem) {
      setError(problem);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave({ name: name.trim(), amount, dueDate, repeat: monthly ? 'monthly' : 'none' }, requestId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Chưa lưu được, bạn thử lại sau nhé.');
      setSaving(false);
    }
  };

  const field = 'mt-1 block w-full rounded-xl bg-surface px-3.5 py-2.5 text-[16px] text-ink placeholder:text-ink-subtle focus:bg-card focus:outline-none focus:ring-2 focus:ring-brand-300';

  return (
    <div className="absolute inset-0 z-40 flex flex-col justify-end">
      <div className="absolute inset-0 animate-fade-up bg-black/40" onClick={onClose} />
      <form
        role="dialog"
        aria-label={title}
        onSubmit={submit}
        noValidate
        onChange={() => setError(null)}
        className="relative animate-slide-up rounded-t-3xl bg-card px-4 pb-[max(1.25rem,env(safe-area-inset-bottom))] pt-3 shadow-2xl"
      >
        <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-line" />
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-base font-bold text-ink">{title}</h3>
          <button type="button" onClick={onClose} className="rounded-full p-1.5 text-ink-muted hover:bg-surface" aria-label="Đóng">
            <CloseIcon width={18} height={18} />
          </button>
        </div>

        <div className="space-y-3">
          <label className="block text-[13px] font-semibold text-ink-muted">
            Tên khoản
            <input
              value={name}
              maxLength={NAME_MAX}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ví dụ: Tiền điện"
              autoFocus={!editing}
              className={field}
            />
          </label>

          <label className="block text-[13px] font-semibold text-ink-muted">
            Số tiền (đồng)
            <input
              value={amount ? vnd.format(amount) : ''}
              inputMode="numeric"
              onChange={(e) => setAmount(Math.min(Number(e.target.value.replace(/\D/g, '').slice(0, 10)) || 0, AMOUNT_MAX * 10))}
              placeholder="350.000"
              className={field}
            />
          </label>

          <label className="block text-[13px] font-semibold text-ink-muted">
            Ngày đến hạn
            <input type="date" value={dueDate} min={earliest} onChange={(e) => setDueDate(e.target.value)} className={field} />
            <span className="mt-1 block text-[11px] font-normal text-ink-subtle">
              Thẻ nhắc hiện các khoản tới hạn trong 7 ngày tới; khoản xa hơn sẽ hiện khi gần tới hạn.
            </span>
          </label>

          {!editing && (
            <label className="flex items-center justify-between rounded-xl bg-surface px-3.5 py-2.5 text-[14px] font-semibold text-ink">
              Lặp lại hằng tháng
              <input
                type="checkbox"
                role="switch"
                checked={monthly}
                onChange={(e) => setMonthly(e.target.checked)}
                className="peer sr-only"
              />
              <span
                aria-hidden
                className="relative h-6 w-11 rounded-full bg-line transition peer-checked:bg-brand-600 peer-focus-visible:ring-2 peer-focus-visible:ring-brand-300 after:absolute after:left-0.5 after:top-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:shadow after:transition peer-checked:after:translate-x-5"
              />
            </label>
          )}
        </div>

        {error && (
          <p role="alert" className="mt-3 text-[13px] font-medium text-red-600 dark:text-red-300">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={saving}
          className="mt-4 w-full rounded-xl bg-brand-600 py-3 text-[15px] font-bold text-white shadow-md shadow-brand-600/30 transition hover:bg-brand-700 active:scale-[0.98] disabled:opacity-60"
        >
          {saving ? 'Đang lưu…' : 'Lưu'}
        </button>

        {editing && (
          <button
            type="button"
            onClick={remove}
            disabled={saving}
            className={`mt-2 w-full rounded-xl py-3 text-[15px] font-bold transition active:scale-[0.98] disabled:opacity-60 ${
              confirmDelete ? 'bg-red-600 text-white hover:bg-red-700' : 'text-red-600 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/15'
            }`}
          >
            {confirmDelete ? 'Bấm lần nữa để xoá' : 'Xoá lời nhắc'}
          </button>
        )}
      </form>
    </div>
  );
}
