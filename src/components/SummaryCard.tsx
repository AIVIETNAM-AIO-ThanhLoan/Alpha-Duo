import { useMemo, useState } from 'react';
import { getSeedForecastInput } from '../data/seed';
import type { AccountSummary, DemoAccount } from '../types';
import { describeForecast, projectBalance, type BalanceForecast } from '../utils/forecast';
import { formatVND } from '../utils/format';
import ForecastSheet from './ForecastSheet';
import { AlertIcon, ChevronDownIcon, EyeIcon, EyeOffIcon } from './icons';

interface Props {
  persona: DemoAccount;
  summary: AccountSummary | null;
  loading: boolean;
  /** Biểu đồ dự báo dựng từ dữ liệu mẫu; tắt khi đang dùng backend thật (API chưa trả dãy số dư theo ngày). */
  showForecast: boolean;
}

export default function SummaryCard({ persona, summary, loading, showForecast }: Props) {
  const [open, setOpen] = useState(true);
  const [hidden, setHidden] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const seedInput = useMemo(() => getSeedForecastInput(persona.userId), [persona.userId]);
  const forecast = useMemo(() => (seedInput ? projectBalance(seedInput) : null), [seedInput]);
  const { profile } = persona;
  const money = (n: number | undefined) => (n === undefined ? (loading ? '…' : '—') : hidden ? '••••••' : formatVND(n));
  const days = summary?.daysToPayday;

  return (
    <div className="bg-gradient-to-r from-brand-700 via-brand-600 to-brand-500 dark:from-brand-900 dark:via-brand-800 dark:to-brand-700 px-3 pb-3">
      <div className="rounded-2xl bg-card p-3 shadow-sm">
        <div className="flex items-center justify-between">
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            className="flex min-w-0 flex-1 items-center gap-1 text-left text-xs font-medium text-ink-muted"
            aria-expanded={open}
          >
            <span className="truncate">
              {profile.displayName} · {profile.age} tuổi · {profile.occupation}
            </span>
            <ChevronDownIcon width={16} height={16} className={`shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} />
          </button>
          <button
            type="button"
            onClick={() => setHidden((h) => !h)}
            className="rounded-full p-1 text-ink-subtle hover:bg-brand-soft hover:text-brand-accent"
            aria-label={hidden ? 'Hiện số tiền' : 'Ẩn số tiền'}
          >
            {hidden ? <EyeOffIcon width={16} height={16} /> : <EyeIcon width={16} height={16} />}
          </button>
        </div>

        {open ? (
          <>
          <div className="mt-2 grid grid-cols-3 gap-2">
            <Stat label="Số dư" value={money(summary?.balance)} highlight />
            <Stat label="Đã chi tháng này" value={money(summary?.spentThisMonth)} />
            <Stat
              label={persona.paydayLabel}
              value={`Ngày ${summary?.payday ?? profile.payday}`}
              sub={days === undefined ? (loading ? '…' : '—') : days === 0 ? 'Hôm nay 🎉' : `Còn ${days} ngày`}
            />
          </div>
          {showForecast && forecast && <ForecastLine forecast={forecast} onOpen={() => setSheetOpen(true)} />}
          </>
        ) : (
          <p className="mt-1 text-sm">
            Số dư <span className="font-bold text-brand-accent">{money(summary?.balance)}</span>
          </p>
        )}
      </div>
      {showForecast && forecast && seedInput && (
        <ForecastSheet open={sheetOpen} forecast={forecast} asOf={seedInput.asOf} onClose={() => setSheetOpen(false)} />
      )}
    </div>
  );
}

function Stat({ label, value, sub, highlight }: { label: string; value: string; sub?: string; highlight?: boolean }) {
  return (
    <div className={`min-w-0 rounded-xl px-2 py-1.5 ${highlight ? 'bg-brand-soft' : 'bg-surface'}`}>
      <p className="text-[11px] leading-tight text-ink-muted">{label}</p>
      <p className={`truncate text-[13px] font-bold ${highlight ? 'text-brand-accent' : 'text-ink'}`}>{value}</p>
      {sub && <p className="truncate text-[11px] text-ink-subtle">{sub}</p>}
    </div>
  );
}

function ForecastLine({ forecast, onOpen }: { forecast: BalanceForecast; onOpen: () => void }) {
  const { short, danger } = describeForecast(forecast);
  return (
    <button
      type="button"
      onClick={onOpen}
      className={`mt-2 flex w-full items-center gap-1.5 rounded-xl px-2.5 py-1.5 text-left text-[12px] font-medium transition active:scale-[0.99] ${
        danger
          ? 'bg-warn-50 text-warn-700 hover:bg-warn-100 dark:bg-warn-500/15 dark:text-orange-300'
          : 'bg-surface text-ink-muted hover:bg-brand-soft'
      }`}
      aria-label={`${short}. Xem biểu đồ dự báo`}
    >
      {danger && <AlertIcon width={14} height={14} className="shrink-0" />}
      <span className="min-w-0 flex-1 truncate">{short}</span>
      <span className="shrink-0 font-semibold">Xem ›</span>
    </button>
  );
}
