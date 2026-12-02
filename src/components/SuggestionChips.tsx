import type { ReactNode } from 'react';

interface Props {
  /** Phần tử đứng đầu hàng, ví dụ chip "🔥 Giữ chuỗi" */
  leading?: ReactNode;
  suggestions: string[];
  disabled?: boolean;
  onPick: (text: string) => void;
}

export default function SuggestionChips({ leading, suggestions, disabled, onPick }: Props) {
  return (
    <div className="no-scrollbar flex gap-2 overflow-x-auto px-3 pb-2 pt-1">
      {leading}
      {suggestions.map((s) => (
        <button
          key={s}
          type="button"
          disabled={disabled}
          onClick={() => onPick(s)}
          className="shrink-0 whitespace-nowrap rounded-full border border-brand-line bg-card px-3.5 py-1.5 text-[13px] font-medium text-brand-fg shadow-sm transition hover:bg-brand-soft active:scale-95 disabled:opacity-50"
        >
          {s}
        </button>
      ))}
    </div>
  );
}
