import { useEffect, useState } from 'react';
import type { Checkin } from '../services/challengeService';
import type { Challenge } from '../types';
import { formatVND } from '../utils/format';
import { DAY_SYMBOL, dayMonth, flameLit, shortMoney } from '../utils/streak';
import { CloseIcon } from './icons';

interface Props {
  open: boolean;
  challenge: Challenge;
  /** Cách gọi người dùng theo hồ sơ: "bạn", "cô"... */
  you: string;
  busy: boolean;
  error: string | null;
  cheer: string | null;
  onCheckin: (input: Checkin) => Promise<void>;
  onStop: () => Promise<void>;
  onNewChallenge: () => void;
  onClose: () => void;
}

const CELL: Record<string, string> = {
  kept: 'bg-brand-600 text-white',
  rescued: 'bg-brand-200 text-brand-800',
  missed: 'bg-line text-ink-subtle',
  pending: 'border-2 border-dashed border-brand-300 text-ink-subtle',
  upcoming: 'border border-line text-ink-subtle',
};

/** Thẻ chi tiết thử thách: tiền đã tiết kiệm, từng ngày, ghi nhận hôm nay, cứu chuỗi, dừng. */
export default function StreakCard({ open, challenge: c, you, busy, error, cheer, onCheckin, onStop, onNewChallenge, onClose }: Props) {
  const [askRescue, setAskRescue] = useState(false);
  const [askStop, setAskStop] = useState(false);
  const [pop, setPop] = useState(0);

  useEffect(() => {
    if (!open) return;
    setAskRescue(false);
    setAskStop(false);
  }, [open]);

  if (!open) return null;

  const running = c.phase === 'running';
  const canCheckin = running && c.todayStatus === 'pending';
  const lit = flameLit(c);
  const openEnded = c.targetDays === null;

  // Lỗi đã hiện qua `error`; ở đây chỉ cần không để lỗi lan ra ngoài
  const run = (input: Checkin) =>
    onCheckin(input).then(
      () => {
        setAskRescue(false);
        if (input.result === 'kept' || input.rescue) setPop((n) => n + 1);
      },
      () => undefined,
    );

  const missed = () => (c.rescuesLeft > 0 ? setAskRescue(true) : run({ result: 'missed' }));

  return (
    <div className="absolute inset-0 z-40 flex flex-col justify-end">
      <div className="absolute inset-0 animate-fade-up bg-black/40" onClick={onClose} />
      <section role="dialog" aria-label={c.title} className="relative max-h-[88%] animate-slide-up overflow-y-auto rounded-t-3xl bg-card px-4 pb-6 pt-3 shadow-xl">
        <div className="mb-2 flex items-center gap-2">
          <span key={pop} className={`text-2xl leading-none ${pop ? 'animate-flame-pop' : ''} ${lit ? '' : 'opacity-40 grayscale'}`} aria-hidden>
            🔥
          </span>
          <h2 className="min-w-0 flex-1 truncate text-[16px] font-bold text-ink">{c.title}</h2>
          <button type="button" onClick={onClose} aria-label="Đóng" className="rounded-full p-1.5 text-ink-muted hover:bg-surface">
            <CloseIcon width={20} height={20} />
          </button>
        </div>

        {openEnded && running && (
          <p className="mb-1 text-[28px] font-extrabold leading-none text-brand-600 dark:text-brand-300">
            {c.streak} <span className="text-[15px] font-semibold text-ink-muted">ngày liên tiếp</span>
          </p>
        )}
        {c.phase === 'completed' ? (
          <p className="text-[20px] font-bold leading-snug text-ink">
            {c.heldDays}/{c.targetDays} 🔥 tiết kiệm <span className="text-brand-600 dark:text-brand-300">{formatVND(c.savedSoFar)}</span>
          </p>
        ) : (
          <p className="text-[17px] font-semibold leading-snug text-ink">
            Không {c.keyword} từ {dayMonth(c.startDate)} tới nay, {you} đã tiết kiệm{' '}
            <span className="text-[22px] font-bold text-brand-600 dark:text-brand-300">{formatVND(c.savedSoFar)}</span>
          </p>
        )}
        {!openEnded && (
          <>
            <p className="mt-1 text-[12px] text-ink-muted">
              {running
                ? `Giữ đủ ${c.targetDays} ngày sẽ được ${formatVND(c.savedIfComplete ?? 0)} · còn ${c.daysLeft ?? 0} ngày`
                : c.phase === 'ended'
                  ? `Thử thách đã kết thúc, giữ được ${c.heldDays}/${c.targetDays} ngày`
                  : `Chuỗi dài nhất ${c.bestStreak} ngày`}
            </p>
            <ol className="mt-3 flex flex-wrap gap-x-1.5 gap-y-2" aria-label="Từng ngày">
              {c.days.map((d) => (
                <li key={d.date} className="flex w-9 flex-col items-center">
                  <span
                    title={dayMonth(d.date)}
                    className={`flex h-8 w-8 items-center justify-center rounded-full text-[13px] font-bold ${CELL[d.result]}`}
                  >
                    {DAY_SYMBOL[d.result] || dayMonth(d.date).slice(0, 2)}
                  </span>
                  <span className="mt-0.5 text-[10px] text-ink-subtle">{d.amount ? `+${shortMoney(d.amount)}` : ''}</span>
                </li>
              ))}
            </ol>
          </>
        )}

        {cheer && (
          <p className="mt-3 animate-fade-up rounded-xl bg-brand-soft px-3 py-2 text-[13px] font-medium text-brand-fg">{cheer}</p>
        )}

        {canCheckin && !askRescue && (
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => run({ result: 'kept' })}
              className="flex-[3] rounded-xl bg-brand-600 px-3 py-2 text-[13px] font-semibold text-white transition hover:bg-brand-700 active:scale-[0.97] disabled:opacity-60"
            >
              Hôm nay giữ được 💪
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={missed}
              className="flex-[2] rounded-xl bg-brand-soft px-3 py-2 text-[13px] font-semibold text-brand-fg transition hover:bg-brand-softer active:scale-[0.97] disabled:opacity-60"
            >
              Lỡ rồi 😅
            </button>
          </div>
        )}

        {canCheckin && askRescue && (
          <div className="mt-3 rounded-xl border border-brand-line p-3">
            <p className="text-[14px] font-semibold text-ink">Dùng lượt cứu chuỗi không? 🛟</p>
            <p className="text-[12px] text-ink-muted">Ngày hôm nay vẫn tính là giữ được, chuỗi giữ nguyên.</p>
            <div className="mt-2 flex gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => run({ result: 'missed', rescue: true })}
                className="flex-1 rounded-xl bg-brand-600 px-3 py-1.5 text-[12px] font-semibold text-white disabled:opacity-60"
              >
                Dùng lượt cứu
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => run({ result: 'missed' })}
                className="flex-1 rounded-xl bg-brand-soft px-3 py-1.5 text-[12px] font-semibold text-brand-fg disabled:opacity-60"
              >
                Không, làm lại sau
              </button>
            </div>
          </div>
        )}

        {running && (
          <p className="mt-2 text-[12px] text-ink-subtle">
            {c.rescuesLeft > 0 ? `Còn ${c.rescuesLeft} lần cứu chuỗi` : 'Đã dùng lượt cứu chuỗi'}
          </p>
        )}

        {error && (
          <p role="alert" className="mt-2 text-[13px] font-medium text-red-600 dark:text-red-300">
            {error}
          </p>
        )}

        {!running && (
          <button
            type="button"
            onClick={onNewChallenge}
            className="mt-4 w-full rounded-xl bg-brand-600 px-3 py-2 text-[13px] font-semibold text-white transition hover:bg-brand-700"
          >
            Chọn thử thách tiếp theo 🔥
          </button>
        )}

        {running &&
          (askStop ? (
            <div className="mt-4 flex items-center gap-2 text-[13px]">
              <span className="min-w-0 flex-1 text-ink">Dừng thử thách này?</span>
              <button type="button" disabled={busy} onClick={() => onStop().catch(() => undefined)} className="rounded-lg bg-line px-3 py-1.5 font-semibold text-ink disabled:opacity-60">
                Dừng
              </button>
              <button type="button" onClick={() => setAskStop(false)} className="rounded-lg px-3 py-1.5 font-semibold text-brand-fg">
                Không
              </button>
            </div>
          ) : (
            <button type="button" onClick={() => setAskStop(true)} className="mt-4 text-[12px] font-medium text-ink-subtle underline-offset-2 hover:underline">
              Dừng thử thách
            </button>
          ))}
      </section>
    </div>
  );
}
