import type { AlertAction, ChatMessage } from '../types';
import { formatTime } from '../utils/format';
import { renderMarkdown } from '../utils/markdown';
import AlertCard from './AlertCard';
import { AssistantAvatar } from './Avatar';

interface Props {
  message: ChatMessage;
  onAlertAction: (messageId: string, action: AlertAction) => void;
  onImageClick: (src: string) => void;
}

export default function MessageBubble({ message, onAlertAction, onImageClick }: Props) {
  const isUser = message.role === 'user';
  const time = <span className="mt-1 px-1 text-[11px] text-ink-subtle">{formatTime(message.createdAt)}</span>;

  if (isUser) {
    return (
      <div className="flex animate-fade-up flex-col items-end">
        <div className="flex max-w-[82%] flex-col items-end gap-1">
          {message.image && (
            <button type="button" onClick={() => onImageClick(message.image!)} className="overflow-hidden rounded-2xl rounded-br-md shadow-sm">
              <img src={message.image} alt="Ảnh đã gửi" className="max-h-60 w-auto max-w-full object-cover" />
            </button>
          )}
          {message.content && (
            <div className="whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-brand-600 px-3.5 py-2.5 text-[15px] leading-relaxed text-white shadow-sm">
              {message.content}
            </div>
          )}
        </div>
        {time}
      </div>
    );
  }

  return (
    <div className="flex animate-fade-up items-end gap-2">
      <AssistantAvatar size={28} />
      <div className="flex min-w-0 max-w-[82%] flex-col items-start">
        {message.kind === 'alert' && message.alert ? (
          <AlertCard alert={message.alert} resolved={message.resolved} onAction={(a) => onAlertAction(message.id, a)} />
        ) : (
          <div className="break-words rounded-2xl rounded-bl-md bg-card px-3.5 py-2.5 text-[15px] leading-relaxed text-ink shadow-sm">
            {renderMarkdown(message.content)}
          </div>
        )}
        {time}
      </div>
    </div>
  );
}
