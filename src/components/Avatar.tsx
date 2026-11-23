import { WalletIcon } from './icons';

export function AssistantAvatar({ size = 36 }: { size?: number }) {
  return (
    <div
      className="flex shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-brand-700 text-white shadow-sm"
      style={{ width: size, height: size }}
    >
      <WalletIcon width={size * 0.5} height={size * 0.5} />
    </div>
  );
}

export function PersonaAvatar({ initial, className, size = 36 }: { initial: string; className: string; size?: number }) {
  return (
    <div
      className={`flex shrink-0 items-center justify-center rounded-full font-semibold text-white ${className}`}
      style={{ width: size, height: size, fontSize: size * 0.42 }}
    >
      {initial}
    </div>
  );
}
