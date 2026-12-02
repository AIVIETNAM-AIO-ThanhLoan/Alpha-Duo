import type { Challenge } from '../types';
import { flameLit } from '../utils/streak';

interface Props {
  challenge: Challenge;
  busy: boolean;
  onOpen: () => void;
  /** Hôm qua quên ghi nhận và còn lượt cứu: hỏi một lần khi mở app */
  onRescueYesterday: () => void;
}

/** Thanh nhỏ dưới thẻ tóm tắt: "🔥 3 · 7 ngày không trà sữa". */
export default function StreakBar({ challenge, busy, onOpen, onRescueYesterday }: Props) {
  const lit = flameLit(challenge);
  const done = challenge.phase === 'completed';
  return (
    <div className="border-b border-line bg-surface px-3 py-1.5">
      <button
        type="button"
        onClick={onOpen}
        aria-label={`Xem thử thách ${challenge.title}`}
        className="flex w-full items-center gap-2 rounded-xl px-1 py-0.5 text-left text-[13px] transition hover:bg-card"
      >
        <span className={`text-lg leading-none ${lit ? '' : 'opacity-40 grayscale'}`} aria-hidden>
          {done ? '🎉' : '🔥'}
        </span>
        <span className={`font-bold ${lit ? 'text-brand-600 dark:text-brand-300' : 'text-ink-muted'}`}>
          {done ? `${challenge.heldDays}/${challenge.targetDays}` : challenge.streak}
        </span>
        <span className="text-ink-subtle">·</span>
        <span className="min-w-0 flex-1 truncate text-ink">{challenge.title}</span>
        {challenge.phase === 'running' && challenge.todayStatus === 'pending' && (
          <span className="shrink-0 text-[11px] text-ink-subtle">Hôm nay chưa ghi nhận</span>
        )}
      </button>
      {challenge.canRescueYesterday && (
        <div className="mt-1 flex items-center gap-2 rounded-xl bg-brand-soft px-2.5 py-1.5 text-[12px] text-brand-fg">
          <span className="min-w-0 flex-1">Hôm qua chưa ghi nhận. Dùng lượt cứu chuỗi không? 🛟</span>
          <button
            type="button"
            disabled={busy}
            onClick={onRescueYesterday}
            className="shrink-0 rounded-lg bg-brand-600 px-2.5 py-1 font-semibold text-white disabled:opacity-60"
          >
            Cứu chuỗi
          </button>
        </div>
      )}
    </div>
  );
}
