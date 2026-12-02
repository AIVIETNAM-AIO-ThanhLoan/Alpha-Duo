import { useState } from 'react';
import type { DemoAccount } from '../types';
import { formatVND } from '../utils/format';
import { dueLabel, type ReminderView } from '../utils/reminders';
import { shortDate } from '../utils/forecast';
import { AssistantAvatar } from './Avatar';
import { AlertIcon, CheckIcon } from './icons';

interface Props {
  persona: DemoAccount;
  reminders: ReminderView[];
  /** Khoá các khoản người dùng đã bấm "Đã trả" trong phiên này */
  paid: ReadonlySet<string>;
  onPaid: (key: string) => void;
  /** Bấm vào một dòng để sửa hoặc xoá */
  onEdit: (reminder: ReminderView) => void;
}

const VISIBLE_ROWS = 3;

/**
 * Tin đầu tiên của trợ lý khi mở app: khoản quá hạn và khoản tới hạn trong 7 ngày.
 * Chữ do code viết sẵn; khi có khoản quá hạn thì tiêu đề nghiêm túc, không emoji.
 */
export default function ReminderCard({ persona, reminders, paid, onPaid, onEdit }: Props) {
  const [expanded, setExpanded] = useState(false);
  if (reminders.length === 0) return null;

  const open = reminders.filter((r) => !paid.has(r.key));
  // Bạn bè trả trễ không phải tin xấu về tiền của người dùng: không đổi thẻ sang màu cảnh báo.
  const hasOverdue = open.some((r) => r.status === 'overdue' && r.kind !== 'collect');
  const shown = expanded ? open : open.slice(0, VISIBLE_ROWS);
  const hidden = open.length - shown.length;
  const money = (n: number) => (persona.moneyUnit === 'đ' ? formatVND(n) : `${new Intl.NumberFormat('vi-VN').format(n)} đồng`);

  return (
    <div className="flex animate-fade-up items-end gap-2">
      <AssistantAvatar size={28} />
      <section
        aria-label="Nhắc thanh toán"
        className={`w-full max-w-[82%] overflow-hidden rounded-2xl rounded-bl-md border bg-card shadow-sm ${
          hasOverdue ? 'border-red-200 dark:border-red-500/30' : 'border-line'
        }`}
      >
        <header
          className={`flex items-center gap-2 px-3.5 py-2.5 text-sm font-bold ${
            hasOverdue ? 'bg-red-50 text-red-700 dark:bg-red-500/15 dark:text-red-300' : 'bg-brand-soft text-brand-fg'
          }`}
        >
          {hasOverdue && <AlertIcon width={16} height={16} className="shrink-0" />}
          {open.length === 0 ? persona.reminderTitles.done : hasOverdue ? persona.reminderTitles.overdue : persona.reminderTitles.soon}
        </header>

        {open.length === 0 ? (
          <p className="flex items-center gap-1.5 px-3.5 py-3 text-[13px] text-ink-muted">
            <CheckIcon width={14} height={14} /> Đã xử lý hết các khoản nhắc
          </p>
        ) : (
          <ul className="divide-y divide-line">
            {shown.map((r) => (
              <li key={r.key} className="flex items-center gap-2 px-3.5 py-2.5">
                <button
                  type="button"
                  onClick={() => onEdit(r)}
                  aria-label={`Sửa hoặc xoá ${r.name}`}
                  className="-my-1 min-w-0 flex-1 rounded-lg py-1 text-left transition hover:bg-surface"
                >
                  <p className="flex items-center gap-1.5 text-[14px] font-semibold text-ink">
                    {r.kind === 'collect' && (
                      <span className="shrink-0 rounded-md bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300">
                        Đòi tiền
                      </span>
                    )}
                    <span className="truncate">{r.name}</span>
                  </p>
                  <p className="text-[12px]">
                    <span className={r.status === 'overdue' ? 'font-semibold text-red-600 dark:text-red-300' : r.daysLeft <= 1 ? 'font-semibold text-warn-600 dark:text-orange-300' : 'text-ink-muted'}>
                      {dueLabel(r)}
                    </span>
                    <span className="text-ink-subtle"> · {shortDate(r.dueDate)}</span>
                  </p>
                </button>
                <span className={`shrink-0 text-[14px] font-bold ${r.kind === 'collect' ? 'text-emerald-600 dark:text-emerald-300' : 'text-ink'}`}>
                  {r.kind === 'collect' ? '+' : ''}
                  {money(r.amount)}
                </span>
                <button
                  type="button"
                  onClick={() => onPaid(r.key)}
                  aria-label={`Đánh dấu ${r.kind === 'collect' ? 'đã nhận' : 'đã trả'} ${r.name}`}
                  className="shrink-0 rounded-lg bg-brand-soft px-2.5 py-1.5 text-[12px] font-semibold text-brand-fg transition hover:bg-brand-softer active:scale-[0.97]"
                >
                  {r.kind === 'collect' ? 'Đã nhận' : 'Đã trả'}
                </button>
              </li>
            ))}
          </ul>
        )}

        {hidden > 0 && (
          <button
            type="button"
            onClick={() => setExpanded(true)}
            className="w-full border-t border-line px-3.5 py-2 text-left text-[12px] font-semibold text-brand-fg hover:bg-surface"
          >
            +{hidden} khoản khác
          </button>
        )}
      </section>
    </div>
  );
}
