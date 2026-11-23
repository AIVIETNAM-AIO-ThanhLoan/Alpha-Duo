import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { fileToResizedDataUrl } from '../utils/image';
import { CameraIcon, CloseIcon, ImageIcon, PaperclipIcon, SendIcon } from './icons';

interface Props {
  disabled?: boolean;
  onSend: (text: string, image?: string) => void;
}

const MAX_HEIGHT = 120;

export default function ChatInput({ disabled, onSend }: Props) {
  const [text, setText] = useState('');
  const [image, setImage] = useState<string | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);
  const galleryRef = useRef<HTMLInputElement>(null);
  const cameraRef = useRef<HTMLInputElement>(null);

  // Tự giãn dòng
  useLayoutEffect(() => {
    const ta = taRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = `${Math.min(ta.scrollHeight, MAX_HEIGHT)}px`;
    ta.style.overflowY = ta.scrollHeight > MAX_HEIGHT ? 'auto' : 'hidden';
  }, [text]);

  useEffect(() => {
    if (!error) return;
    const t = setTimeout(() => setError(null), 3000);
    return () => clearTimeout(t);
  }, [error]);

  const canSend = !disabled && (text.trim().length > 0 || Boolean(image));

  const submit = () => {
    if (!canSend) return;
    onSend(text.trim(), image ?? undefined);
    setText('');
    setImage(null);
    taRef.current?.focus();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  };

  const onFile = async (file?: File) => {
    setMenuOpen(false);
    if (!file) return;
    if (!file.type.startsWith('image/')) return setError('Vui lòng chọn tệp ảnh.');
    try {
      setImage(await fileToResizedDataUrl(file));
    } catch {
      setError('Không đọc được ảnh, thử ảnh khác nhé.');
    }
  };

  return (
    <div className="relative border-t border-line bg-card px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-2">
      {error && <p className="mb-2 rounded-lg bg-warn-50 px-3 py-1.5 text-xs text-warn-700 dark:bg-warn-500/15 dark:text-orange-300">{error}</p>}

      {image && (
        <div className="mb-2 flex animate-fade-up items-center gap-2">
          <div className="relative">
            <img src={image} alt="Ảnh sẽ gửi" className="h-20 w-20 rounded-xl border border-line object-cover" />
            <button
              type="button"
              onClick={() => setImage(null)}
              className="absolute -right-2 -top-2 flex h-6 w-6 items-center justify-center rounded-full bg-ink text-card shadow"
              aria-label="Xoá ảnh"
            >
              <CloseIcon width={14} height={14} />
            </button>
          </div>
          <p className="text-xs text-ink-muted">Ảnh đã sẵn sàng. Thêm lời nhắn nếu muốn.</p>
        </div>
      )}

      {menuOpen && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setMenuOpen(false)} />
          <div className="absolute bottom-full left-3 z-20 mb-2 w-48 animate-fade-up overflow-hidden rounded-2xl border border-line bg-card shadow-xl">
            <MenuItem icon={<ImageIcon width={18} height={18} />} label="Chọn ảnh từ máy" onClick={() => galleryRef.current?.click()} />
            <MenuItem icon={<CameraIcon width={18} height={18} />} label="Chụp ảnh" onClick={() => cameraRef.current?.click()} />
          </div>
        </>
      )}

      <input ref={galleryRef} type="file" accept="image/*" hidden onChange={(e) => { onFile(e.target.files?.[0]); e.target.value = ''; }} />
      <input ref={cameraRef} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { onFile(e.target.files?.[0]); e.target.value = ''; }} />

      <div className="flex items-end gap-2">
        <button
          type="button"
          onClick={() => setMenuOpen((o) => !o)}
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full transition active:scale-95 ${
            menuOpen ? 'bg-brand-softer text-brand-fg' : 'text-ink-muted hover:bg-brand-soft hover:text-brand-accent'
          }`}
          aria-label="Đính kèm ảnh"
          aria-expanded={menuOpen}
        >
          <PaperclipIcon />
        </button>
        <div className="flex min-w-0 flex-1 items-center rounded-3xl bg-surface px-4 py-2.5 ring-brand-300 focus-within:bg-card focus-within:ring-2">
          <textarea
            ref={taRef}
            rows={1}
            value={text}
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

function MenuItem({ icon, label, onClick }: { icon: ReactNode; label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="flex w-full items-center gap-3 px-4 py-3 text-left text-sm text-ink hover:bg-brand-soft">
      <span className="text-brand-accent">{icon}</span>
      {label}
    </button>
  );
}
