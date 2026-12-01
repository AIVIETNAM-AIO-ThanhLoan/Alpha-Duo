import { useEffect } from 'react';
import type { BalanceForecast, SpendingAllowance } from '../utils/forecast';
import BalanceForecastChart from './BalanceForecastChart';
import { CloseIcon } from './icons';

interface Props {
  open: boolean;
  forecast: BalanceForecast;
  allowance: SpendingAllowance;
  asOf: string;
  /** Số liệu tính từ dữ liệu mẫu ở máy, không phải từ backend */
  sample: boolean;
  onClose: () => void;
}

/** Bảng trượt từ dưới lên, hiện biểu đồ số dư dự báo đầy đủ. */
export default function ForecastSheet({ open, forecast, allowance, asOf, sample, onClose }: Props) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="absolute inset-0 z-40 flex flex-col justify-end">
      <div className="absolute inset-0 animate-fade-up bg-black/40" onClick={onClose} />
      <div
        role="dialog"
        aria-label="Dự báo số dư tới ngày lương"
        className="relative animate-slide-up rounded-t-3xl bg-card px-4 pb-[max(1.25rem,env(safe-area-inset-bottom))] pt-3 shadow-2xl"
      >
        <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-line" />
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-base font-bold text-ink">Dự báo số dư tới ngày lương</h3>
          <button type="button" onClick={onClose} className="rounded-full p-1.5 text-ink-muted hover:bg-surface" aria-label="Đóng">
            <CloseIcon width={18} height={18} />
          </button>
        </div>
        <BalanceForecastChart forecast={forecast} allowance={allowance} asOf={asOf} sample={sample} />
      </div>
    </div>
  );
}
