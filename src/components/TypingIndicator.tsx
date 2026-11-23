import { AssistantAvatar } from './Avatar';

export default function TypingIndicator() {
  return (
    <div className="flex animate-fade-up items-end gap-2" role="status" aria-label="Trợ lý đang trả lời">
      <AssistantAvatar size={28} />
      <div className="flex items-center gap-1 rounded-2xl rounded-bl-md bg-card px-4 py-3 shadow-sm">
        {[0, 150, 300].map((d) => (
          <span key={d} className="h-2 w-2 animate-bounce-dot rounded-full bg-brand-400" style={{ animationDelay: `${d}ms` }} />
        ))}
      </div>
    </div>
  );
}
