import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ApiError, newRequestId } from '../services/apiClient';
import { fetchSuggestions, type ChallengeSuggestion, type NewChallenge } from '../services/challengeService';
import { formatVND } from '../utils/format';
import { CloseIcon } from './icons';

interface Props {
  open: boolean;
  userId: string;
  /** Tạo thử thách; lỗi được ném ra để bảng hiện thông báo */
  onStart: (input: NewChallenge, requestId: string) => Promise<void>;
  onClose: () => void;
}

const KEYWORD_MAX = 40;
const AMOUNT_MIN = 1_000;
const AMOUNT_MAX = 1_000_000;
const NETWORK_ERROR = 'Chưa kết nối được máy chủ, bạn thử lại nhé.';

/**
 * Bảng chọn khoản để giữ chuỗi: 2 khoản người dùng hay chi + ô tự nhập. Chọn là bắt đầu luôn,
 * không chọn số ngày: giữ được bao nhiêu ngày thì chuỗi dài bấy nhiêu.
 */
export default function ChallengePicker({ open, userId, onStart, onClose }: Props) {
  const [items, setItems] = useState<ChallengeSuggestion[] | null>(null);
  const [keyword, setKeyword] = useState('');
  /** Chỉ hiện khi khoản tự nhập không có trong chi tiêu gần đây (AMOUNT_NEEDED) */
  const [askAmount, setAskAmount] = useState(false);
  const [amount, setAmount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Mỗi khoản một requestId, giữ nguyên khi bấm lại sau lỗi để backend không tạo trùng
  const requestIds = useRef(new Map<string, string>());
  const requestIdFor = (keyword: string) => {
    const id = requestIds.current.get(keyword) ?? newRequestId();
    requestIds.current.set(keyword, id);
    return id;
  };

  useEffect(() => {
    if (!open) return;
    setItems(null);
    setKeyword('');
    setAskAmount(false);
    setAmount(0);
    setError(null);
    requestIds.current.clear();
    fetchSuggestions(userId)
      .then(setItems)
      .catch(() => setItems([]));
  }, [open, userId]);

  if (!open) return null;

  const start = async (input: NewChallenge) => {
    setBusy(true);
    setError(null);
    try {
      await onStart(input, requestIdFor(input.keyword));
      onClose();
    } catch (err) {
      if (err instanceof ApiError && err.code === 'AMOUNT_NEEDED') setAskAmount(true);
      setError(err instanceof ApiError ? err.message : NETWORK_ERROR);
    } finally {
      setBusy(false);
    }
  };

  const submitTyped = (e: FormEvent) => {
    e.preventDefault();
    const name = keyword.trim();
    if (!name) return setError('Bạn gõ tên khoản muốn nhịn giúp mình nhé.');
    if (askAmount && (amount < AMOUNT_MIN || amount > AMOUNT_MAX)) {
      return setError(`Số tiền mỗi ngày từ ${formatVND(AMOUNT_MIN)} đến ${formatVND(AMOUNT_MAX)}.`);
    }
    void start({ keyword: name, dailyAmount: askAmount ? amount : null });
  };

  return (
    <div className="absolute inset-0 z-40 flex flex-col justify-end">
      <div className="absolute inset-0 animate-fade-up bg-black/40" onClick={onClose} />
      <section role="dialog" aria-label="Chọn khoản giữ chuỗi" className="relative animate-slide-up rounded-t-3xl bg-card px-4 pb-6 pt-3 shadow-xl">
        <div className="mb-1 flex items-center gap-2">
          <h2 className="min-w-0 flex-1 text-[16px] font-bold text-ink">🔥 Giữ chuỗi: nhịn khoản nào?</h2>
          <button type="button" onClick={onClose} aria-label="Đóng" className="rounded-full p-1.5 text-ink-muted hover:bg-surface">
            <CloseIcon width={20} height={20} />
          </button>
        </div>
        <p className="mb-3 text-[12px] text-ink-muted">Giữ được bao nhiêu ngày, chuỗi dài bấy nhiêu. Mỗi ngày giữ được là tiết kiệm thêm.</p>

        <div className="space-y-2">
          {items === null ? (
            <p className="py-3 text-center text-[13px] text-ink-subtle">Đang xem bạn hay chi gì…</p>
          ) : (
            items.map((i) => (
              <button
                key={i.keyword}
                type="button"
                disabled={busy}
                onClick={() => start({ keyword: i.keyword.toLowerCase() })}
                className="flex w-full items-center gap-3 rounded-2xl border border-brand-line bg-card px-3.5 py-3 text-left transition hover:bg-brand-soft active:scale-[0.98] disabled:opacity-60"
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[15px] font-semibold text-ink">Không {i.keyword.toLowerCase()}</span>
                  <span className="text-[12px] text-ink-muted">Bạn hay chi khoảng {formatVND(i.dailyAmount)}/ngày</span>
                </span>
                <span className="shrink-0 rounded-lg bg-brand-600 px-2.5 py-1.5 text-[12px] font-semibold text-white">Bắt đầu</span>
              </button>
            ))
          )}
        </div>

        <form onSubmit={submitTyped} className="mt-3 rounded-2xl border border-line p-3">
          <label className="text-[12px] font-semibold text-ink-muted" htmlFor="challenge-keyword">
            Khoản khác…
          </label>
          <input
            id="challenge-keyword"
            value={keyword}
            maxLength={KEYWORD_MAX}
            onChange={(e) => {
              setKeyword(e.target.value);
              setAskAmount(false);
            }}
            placeholder="Ví dụ: nhậu, mua skin game"
            className="mt-1 w-full rounded-xl border border-line bg-surface px-3 py-2.5 text-[15px] text-ink outline-none focus:border-brand-400"
          />
          {askAmount && (
            <>
              <label className="mt-2 block text-[12px] font-semibold text-ink-muted" htmlFor="challenge-amount">
                Mỗi ngày thường chi bao nhiêu? (đồng)
              </label>
              <input
                id="challenge-amount"
                inputMode="numeric"
                value={amount ? new Intl.NumberFormat('vi-VN').format(amount) : ''}
                onChange={(e) => setAmount(Number(e.target.value.replace(/\D/g, '')) || 0)}
                placeholder="Ví dụ: 50.000"
                className="mt-1 w-full rounded-xl border border-line bg-surface px-3 py-2.5 text-[15px] text-ink outline-none focus:border-brand-400"
              />
            </>
          )}
          <button
            type="submit"
            disabled={busy || !keyword.trim()}
            className="mt-2 w-full rounded-xl bg-brand-600 px-3 py-2 text-[13px] font-semibold text-white transition hover:bg-brand-700 disabled:opacity-50"
          >
            {busy ? 'Đang bắt đầu…' : 'Bắt đầu'}
          </button>
        </form>

        {error && (
          <p role="alert" className="mt-2 text-[13px] font-medium text-red-600 dark:text-red-300">
            {error}
          </p>
        )}
      </section>
    </div>
  );
}
