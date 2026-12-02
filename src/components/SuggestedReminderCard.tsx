import { useState } from 'react';
import { ApiError } from '../services/apiClient';
import type { ChatMessage, SuggestedReminder } from '../types';
import { formatVND } from '../utils/format';
import { shortDate } from '../utils/forecast';
import { CheckIcon, PlusIcon } from './icons';

interface Props {
  suggestion: SuggestedReminder;
  state: ChatMessage['suggestionState'];
  onCreate: () => Promise<void>;
  onDismiss: () => void;
}

const SAVE_ERROR = 'Chưa tạo được lời nhắc, bạn thử lại nhé.';

/**
 * Lời nhắc trợ lý gợi ý dưới câu trả lời. Chưa có gì được lưu:
 * chỉ khi người dùng bấm "Tạo lời nhắc" thì app mới gọi API lời nhắc.
 */
export default function SuggestedReminderCard({ suggestion, state, onCreate, onDismiss }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const collect = suggestion.kind === 'collect';

  const create = async () => {
    setBusy(true);
    setError(null);
    try {
      await onCreate();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : SAVE_ERROR);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label="Gợi ý lời nhắc" className="mt-2 w-full overflow-hidden rounded-2xl border border-line bg-card shadow-sm">
      <div className="px-3.5 py-2.5">
        <p className="text-[12px] font-semibold text-brand-fg">{collect ? 'Lời nhắc đòi tiền' : 'Lời nhắc gửi trả'}</p>
        <p className="mt-0.5 truncate text-[14px] font-semibold text-ink">{suggestion.name}</p>
        <p className="text-[13px] text-ink-muted">
          <span className={`font-bold ${collect ? 'text-emerald-600 dark:text-emerald-300' : 'text-ink'}`}>
            {collect ? '+' : ''}
            {formatVND(suggestion.amount)}
          </span>
          <span className="text-ink-subtle"> · ngày {shortDate(suggestion.dueDate)}</span>
        </p>
      </div>
      {state === 'saved' ? (
        <p className="flex items-center gap-1.5 border-t border-line px-3.5 py-2 text-[12px] text-ink-muted">
          <CheckIcon width={14} height={14} /> Đã thêm vào thẻ nhắc
        </p>
      ) : state === 'dismissed' ? (
        <p className="border-t border-line px-3.5 py-2 text-[12px] text-ink-subtle">Đã bỏ qua</p>
      ) : (
        <div className="flex gap-2 border-t border-line p-2.5">
          <button
            type="button"
            onClick={create}
            disabled={busy}
            className="flex flex-1 items-center justify-center gap-1 rounded-xl bg-brand-600 px-3 py-2 text-[13px] font-semibold text-white transition hover:bg-brand-700 active:scale-[0.97] disabled:opacity-60"
          >
            <PlusIcon width={14} height={14} />
            {busy ? 'Đang tạo…' : 'Tạo lời nhắc'}
          </button>
          <button
            type="button"
            onClick={onDismiss}
            disabled={busy}
            className="flex-1 rounded-xl bg-brand-soft px-3 py-2 text-[13px] font-semibold text-brand-fg transition hover:bg-brand-softer active:scale-[0.97] disabled:opacity-60"
          >
            Để sau
          </button>
        </div>
      )}
      {error && (
        <p role="alert" className="px-3.5 pb-2.5 text-[12px] font-medium text-red-600 dark:text-red-300">
          {error}
        </p>
      )}
    </section>
  );
}
