import { useEffect, useRef, useState } from 'react';
import { APP_CONFIG } from '../config';
import type { AlertAction, ChatMessage, DemoAccount } from '../types';
import { AssistantAvatar } from './Avatar';
import MessageBubble from './MessageBubble';
import TypingIndicator from './TypingIndicator';
import { CloseIcon, SparkleIcon } from './icons';

interface Props {
  persona: DemoAccount;
  messages: ChatMessage[];
  isTyping: boolean;
  onAlertAction: (messageId: string, action: AlertAction) => void;
}

export default function ChatWindow({ persona, messages, isTyping, onAlertAction }: Props) {
  const endRef = useRef<HTMLDivElement>(null);
  const [preview, setPreview] = useState<string | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, isTyping]);

  return (
    <div className="relative min-h-0 flex-1">
      <div className="h-full overflow-y-auto overflow-x-hidden overscroll-contain px-3 py-4">
        {messages.length === 0 && !isTyping ? (
          <Welcome persona={persona} />
        ) : (
          <div className="space-y-3">
            <p className="text-center text-[11px] text-ink-subtle">Hôm nay</p>
            {messages.map((m) => (
              <MessageBubble key={m.id} message={m} onAlertAction={onAlertAction} onImageClick={setPreview} />
            ))}
            {isTyping && <TypingIndicator />}
          </div>
        )}
        <div ref={endRef} />
      </div>

      {preview && (
        <div
          className="absolute inset-0 z-30 flex animate-fade-up items-center justify-center bg-black/80 p-4"
          onClick={() => setPreview(null)}
          role="dialog"
          aria-label="Xem ảnh"
        >
          <button type="button" className="absolute right-3 top-3 rounded-full bg-white/20 p-2 text-white" aria-label="Đóng">
            <CloseIcon />
          </button>
          <img src={preview} alt="Ảnh phóng to" className="max-h-full max-w-full rounded-xl object-contain" />
        </div>
      )}
    </div>
  );
}

function Welcome({ persona }: { persona: DemoAccount }) {
  return (
    <div className="flex h-full animate-fade-up flex-col items-center justify-center px-4 text-center">
      <div className="relative">
        <div className="absolute inset-0 -z-10 scale-150 rounded-full bg-brand-softer blur-2xl" />
        <AssistantAvatar size={72} />
      </div>
      <h2 className="mt-4 text-lg font-bold text-ink">{APP_CONFIG.assistantName}</h2>
      <p className="text-xs text-ink-muted">{APP_CONFIG.tagline}</p>
      <div className="mt-5 rounded-2xl bg-card px-4 py-3.5 text-left text-[15px] leading-relaxed text-ink shadow-sm">
        {persona.greeting}
      </div>
      <p className="mt-4 flex items-center gap-1 text-xs text-ink-subtle">
        <SparkleIcon width={14} height={14} className="text-brand-500" />
        Bấm một gợi ý bên dưới để bắt đầu
      </p>
    </div>
  );
}
