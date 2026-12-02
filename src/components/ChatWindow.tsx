import { useEffect, useRef, type ReactNode } from 'react';
import type { AlertAction, ChatMessage, DemoAccount } from '../types';
import MessageBubble from './MessageBubble';
import TypingIndicator from './TypingIndicator';
import { SparkleIcon } from './icons';

interface Props {
  persona: DemoAccount;
  messages: ChatMessage[];
  isTyping: boolean;
  onAlertAction: (messageId: string, action: AlertAction) => void;
  onCreateSuggested: (message: ChatMessage) => Promise<void>;
  onDismissSuggested: (messageId: string) => void;
  onStartChallenge: (message: ChatMessage) => Promise<void>;
  onDismissChallenge: (messageId: string) => void;
  /** Thẻ nhắc thanh toán, hiện như tin đầu tiên của trợ lý */
  reminderCard?: ReactNode;
}

export default function ChatWindow({
  persona,
  messages,
  isTyping,
  onAlertAction,
  onCreateSuggested,
  onDismissSuggested,
  onStartChallenge,
  onDismissChallenge,
  reminderCard,
}: Props) {
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, isTyping]);

  return (
    <div className="relative min-h-0 flex-1">
      <div className="h-full overflow-y-auto overflow-x-hidden overscroll-contain px-3 py-4">
        {messages.length === 0 && !isTyping ? (
          <Welcome persona={persona} reminderCard={reminderCard} />
        ) : (
          <div className="space-y-3">
            <p className="text-center text-[11px] text-ink-subtle">Hôm nay</p>
            {reminderCard}
            {messages.map((m) => (
              <MessageBubble
                key={m.id}
                message={m}
                onAlertAction={onAlertAction}
                onCreateSuggested={onCreateSuggested}
                onDismissSuggested={onDismissSuggested}
                onStartChallenge={onStartChallenge}
                onDismissChallenge={onDismissChallenge}
              />
            ))}
            {isTyping && <TypingIndicator />}
          </div>
        )}
        <div ref={endRef} />
      </div>

    </div>
  );
}

function Welcome({ persona, reminderCard }: { persona: DemoAccount; reminderCard?: ReactNode }) {
  return (
    <div className="flex min-h-full animate-fade-up flex-col items-center justify-center px-4 text-center">
      <div className="rounded-2xl bg-card px-4 py-3.5 text-left text-[15px] leading-relaxed text-ink shadow-sm">
        {persona.greeting}
      </div>
      {reminderCard && <div className="mt-3 w-full text-left">{reminderCard}</div>}
      <p className="mt-4 flex items-center gap-1 text-xs text-ink-subtle">
        <SparkleIcon width={14} height={14} className="text-brand-500" />
        Bấm một gợi ý bên dưới để bắt đầu
      </p>
    </div>
  );
}
