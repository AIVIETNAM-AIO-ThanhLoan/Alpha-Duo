import { useEffect } from 'react';
import { DEMO_ACCOUNTS } from '../data/personas';
import { formatVND } from '../utils/format';
import { PersonaAvatar } from './Avatar';
import { CheckIcon } from './icons';

interface Props {
  open: boolean;
  currentId: string;
  onSelect: (id: string) => void;
  onClose: () => void;
}

/** Bottom sheet chọn tài khoản mẫu. */
export default function PersonaPicker({ open, currentId, onSelect, onClose }: Props) {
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
        aria-label="Chọn tài khoản mẫu"
        className="relative animate-slide-up rounded-t-3xl bg-card px-4 pb-[max(1.25rem,env(safe-area-inset-bottom))] pt-3 shadow-2xl"
      >
        <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-line" />
        <h3 className="text-base font-bold text-ink">Chọn tài khoản mẫu</h3>
        <p className="mb-3 text-xs text-ink-muted">Đổi tài khoản sẽ bắt đầu cuộc trò chuyện mới.</p>
        <ul className="space-y-2">
          {DEMO_ACCOUNTS.map((a) => {
            const p = a.profile;
            const active = a.userId === currentId;
            return (
              <li key={a.userId}>
                <button
                  type="button"
                  onClick={() => onSelect(a.userId)}
                  className={`flex w-full items-center gap-3 rounded-2xl border p-3 text-left transition active:scale-[0.99] ${
                    active ? 'border-brand-500 bg-brand-soft' : 'border-line hover:bg-surface'
                  }`}
                >
                  <PersonaAvatar initial={a.initial} className={a.avatarClass} size={44} />
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-ink">
                      {p.displayName} <span className="font-normal text-ink-muted">· {p.age} tuổi</span>
                    </p>
                    <p className="truncate text-xs text-ink-muted">{p.occupation}</p>
                    <p className="text-xs text-ink-muted">
                      Số dư <span className="font-semibold text-brand-accent">{formatVND(p.balance)}</span>
                    </p>
                  </div>
                  {active && (
                    <span className="flex h-6 w-6 items-center justify-center rounded-full bg-brand-600 text-white">
                      <CheckIcon width={14} height={14} />
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
