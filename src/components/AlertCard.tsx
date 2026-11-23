import type { AlertAction, AlertData } from '../types';
import { AlertIcon, CheckIcon } from './icons';

interface Props {
  alert: AlertData;
  resolved?: boolean;
  onAction: (action: AlertAction) => void;
}

/** Tin nhắn đặc biệt của trợ lý: cảnh báo tài chính kèm 2 nút hành động. */
export default function AlertCard({ alert, resolved, onAction }: Props) {
  const danger = alert.level === 'danger';
  return (
    <div className="w-full overflow-hidden rounded-2xl rounded-bl-md border border-warn-100 bg-card dark:border-warn-700/40 shadow-sm">
      <div className={`flex items-start gap-2.5 px-3.5 py-3 ${danger ? 'bg-red-50 dark:bg-red-500/15' : 'bg-warn-50 dark:bg-warn-500/15'}`}>
        <div className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-white ${danger ? 'bg-red-500' : 'bg-warn-500'}`}>
          <AlertIcon width={18} height={18} />
        </div>
        <div className="min-w-0">
          <p className={`text-sm font-bold ${danger ? 'text-red-700 dark:text-red-300' : 'text-warn-700 dark:text-orange-300'}`}>{alert.title}</p>
          <p className="mt-0.5 text-[13px] leading-relaxed text-ink">{alert.description}</p>
        </div>
      </div>
      <div className="flex gap-2 p-2.5">
        {resolved ? (
          <p className="flex flex-1 items-center justify-center gap-1 py-1.5 text-xs text-ink-muted">
            <CheckIcon width={14} height={14} /> Đã xử lý
          </p>
        ) : (
          alert.actions.map((a) => (
            <button
              key={a.label}
              type="button"
              onClick={() => onAction(a)}
              className={`flex-1 rounded-xl px-3 py-2 text-[13px] font-semibold transition active:scale-[0.97] ${
                a.variant === 'primary'
                  ? 'bg-brand-600 text-white hover:bg-brand-700'
                  : 'bg-brand-soft text-brand-fg hover:bg-brand-softer'
              }`}
            >
              {a.label}
            </button>
          ))
        )}
      </div>
    </div>
  );
}
