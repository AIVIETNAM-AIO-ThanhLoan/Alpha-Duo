import { useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react';
import { PlusIcon, SendIcon } from './icons';

interface Props {
  disabled?: boolean;
  onSend: (text: string) => void;
  /** Có thì hiện nút + bên trái ô nhắn */
  onAddReminder?: () => void;
}

const MAX_HEIGHT = 120;
/** Giới hạn của `POST /chat` (docs/api-contract.md) */
const MAX_LENGTH = 1000;

export default function ChatInput({ disabled, onSend, onAddReminder }: Props) {
  const [text, setText] = useState('');
  const taRef = useRef<HTMLTextAreaElement>(null);

  // Tự giãn dòng
  useLayoutEffect(() => {
    const ta = taRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = `${Math.min(ta.scrollHeight, MAX_HEIGHT)}px`;
    ta.style.overflowY = ta.scrollHeight > MAX_HEIGHT ? 'auto' : 'hidden';
  }, [text]);

  const canSend = !disabled && text.trim().length > 0;

  const submit = () => {
    if (!canSend) return;
    onSend(text.trim());
    setText('');
    taRef.current?.focus();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  };

  return (
    <div className="border-t border-line bg-card px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-2">
      <div className="flex items-end gap-2">
        {onAddReminder && (
          <button
            type="button"
            onClick={onAddReminder}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-surface text-brand-fg transition hover:bg-brand-soft active:scale-95"
            aria-label="Thêm lời nhắc"
            title="Thêm lời nhắc"
          >
            <PlusIcon width={22} height={22} />
          </button>
        )}
        <div className="flex min-w-0 flex-1 items-center rounded-3xl bg-surface px-4 py-2.5 ring-brand-300 focus-within:bg-card focus-within:ring-2">
          <textarea
            ref={taRef}
            rows={1}
            value={text}
            maxLength={MAX_LENGTH}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Nhắn cho trợ lý…"
            aria-label="Nội dung tin nhắn"
            className="block w-full resize-none bg-transparent text-[16px] leading-6 text-ink placeholder:text-ink-subtle focus:outline-none"
          />
        </div>
        <button
          type="button"
          onClick={submit}
          disabled={!canSend}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white shadow-md shadow-brand-600/30 transition hover:bg-brand-700 active:scale-95 disabled:bg-line disabled:text-ink-subtle disabled:shadow-none"
          aria-label="Gửi"
        >
          <SendIcon width={20} height={20} />
        </button>
      </div>
    </div>
  );
}
