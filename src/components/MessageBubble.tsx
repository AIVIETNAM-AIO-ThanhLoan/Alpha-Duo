import type { AlertAction, ChatMessage } from '../types';
import { formatTime } from '../utils/format';
import { renderMarkdown } from '../utils/markdown';
import AlertCard from './AlertCard';
import ChallengeProposalCard from './ChallengeProposalCard';
import SuggestedReminderCard from './SuggestedReminderCard';
import { AssistantAvatar } from './Avatar';

interface Props {
  message: ChatMessage;
  onAlertAction: (messageId: string, action: AlertAction) => void;
  onCreateSuggested: (message: ChatMessage) => Promise<void>;
  onDismissSuggested: (messageId: string) => void;
  onStartChallenge: (message: ChatMessage) => Promise<void>;
  onDismissChallenge: (messageId: string) => void;
}

export default function MessageBubble({
  message,
  onAlertAction,
  onCreateSuggested,
  onDismissSuggested,
  onStartChallenge,
  onDismissChallenge,
}: Props) {
  const isUser = message.role === 'user';
  const time = <span className="mt-1 px-1 text-[11px] text-ink-subtle">{formatTime(message.createdAt)}</span>;

  if (isUser) {
    return (
      <div className="flex animate-fade-up flex-col items-end">
        <div className="max-w-[82%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-brand-600 px-3.5 py-2.5 text-[15px] leading-relaxed text-white shadow-sm">
          {message.content}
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
        {message.challengeDraft && (
          <ChallengeProposalCard
            draft={message.challengeDraft}
            state={message.challengeState}
            onStart={() => onStartChallenge(message)}
            onDismiss={() => onDismissChallenge(message.id)}
          />
        )}
        {message.suggestion && (
          <SuggestedReminderCard
            suggestion={message.suggestion}
            state={message.suggestionState}
            onCreate={() => onCreateSuggested(message)}
            onDismiss={() => onDismissSuggested(message.id)}
          />
        )}
        {time}
      </div>
    </div>
  );
}
