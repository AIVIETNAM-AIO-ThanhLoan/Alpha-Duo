import { useState } from 'react';
import { ApiError } from '../services/apiClient';
import type { ChatMessage, SuggestedChallenge } from '../types';
import { formatVND } from '../utils/format';
import { CheckIcon } from './icons';

interface Props {
  draft: SuggestedChallenge;
  state: ChatMessage['challengeState'];
  onStart: () => Promise<void>;
  onDismiss: () => void;
}

const START_ERROR = 'Chưa bắt đầu được, bạn thử lại nhé.';

/** Thẻ "Bắt đầu thử thách" dưới câu trả lời. Chỉ khi bấm "Bắt đầu" thử thách mới được tạo. */
export default function ChallengeProposalCard({ draft, state, onStart, onDismiss }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      await onStart();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : START_ERROR);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label="Bắt đầu thử thách" className="mt-2 w-full overflow-hidden rounded-2xl border border-brand-line bg-card shadow-sm">
      <div className="px-3.5 py-2.5">
        <p className="text-[12px] font-semibold text-brand-fg">🔥 Thử thách giữ chuỗi</p>
        <p className="mt-0.5 text-[15px] font-bold text-ink">{draft.title}</p>
        <p className="text-[13px] text-ink-muted">
          {draft.targetDays ? `${draft.targetDays} ngày` : 'Không giới hạn ngày'} · {formatVND(draft.dailyAmount)}/ngày
        </p>
        <p className="mt-1 text-[13px] text-ink">
          {draft.savedIfComplete ? 'Giữ đủ sẽ tiết kiệm ' : 'Mỗi ngày giữ được là thêm '}
          <span className="font-bold text-brand-600 dark:text-brand-300">{formatVND(draft.savedIfComplete ?? draft.dailyAmount)}</span>
        </p>
      </div>
      {state === 'started' ? (
        <p className="flex items-center gap-1.5 border-t border-line px-3.5 py-2 text-[12px] text-ink-muted">
          <CheckIcon width={14} height={14} /> Đã bắt đầu, xem chuỗi ở thanh phía trên
        </p>
      ) : state === 'dismissed' ? (
        <p className="border-t border-line px-3.5 py-2 text-[12px] text-ink-subtle">Đã bỏ qua</p>
      ) : (
        <div className="flex gap-2 border-t border-line p-2.5">
          <button
            type="button"
            onClick={start}
            disabled={busy}
            className="flex-1 rounded-xl bg-brand-600 px-3 py-2.5 text-[13px] font-semibold text-white transition hover:bg-brand-700 active:scale-[0.97] disabled:opacity-60"
          >
            {busy ? 'Đang bắt đầu…' : 'Bắt đầu'}
          </button>
          <button
            type="button"
            onClick={onDismiss}
            disabled={busy}
            className="flex-1 rounded-xl bg-brand-soft px-3 py-2.5 text-[13px] font-semibold text-brand-fg transition hover:bg-brand-softer active:scale-[0.97] disabled:opacity-60"
          >
            Thôi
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
