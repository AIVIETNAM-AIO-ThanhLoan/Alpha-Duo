import type { Challenge } from '../types';

interface Props {
  challenge: Challenge | null;
  disabled?: boolean;
  /** Chưa có thử thách đang chạy: gửi câu gợi ý vào chat */
  onSuggest: () => void;
  /** Đang có thử thách: mở thẻ chi tiết, không gửi tin nhắn */
  onOpen: () => void;
}

/** Chip đầu hàng gợi ý: "🔥 Giữ chuỗi" hoặc "🔥 3 ngày" khi đang có thử thách. */
export default function StreakChip({ challenge, disabled, onSuggest, onOpen }: Props) {
  const running = challenge?.phase === 'running';
  return (
    <button
      type="button"
      disabled={disabled && !running}
      onClick={running ? onOpen : onSuggest}
      className="shrink-0 whitespace-nowrap rounded-full bg-brand-600 px-3.5 py-1.5 text-[13px] font-semibold text-white shadow-sm transition hover:bg-brand-700 active:scale-95 disabled:opacity-50"
    >
      🔥 {running ? `${challenge.streak} ngày` : 'Giữ chuỗi'}
    </button>
  );
}
