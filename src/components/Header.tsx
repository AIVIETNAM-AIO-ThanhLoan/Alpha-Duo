import { APP_CONFIG } from '../config';
import type { DemoAccount } from '../types';
import { AssistantAvatar, PersonaAvatar } from './Avatar';
import type { Theme } from '../hooks/useTheme';
import { ChevronDownIcon, MoonIcon, PlusIcon, SunIcon } from './icons';

interface Props {
  persona: DemoAccount;
  isTyping: boolean;
  theme: Theme;
  onToggleTheme: () => void;
  onOpenPersonaPicker: () => void;
  onNewChat: () => void;
}

export default function Header({ persona, isTyping, theme, onToggleTheme, onOpenPersonaPicker, onNewChat }: Props) {
  return (
    <header className="flex items-center gap-2 bg-gradient-to-r from-brand-700 via-brand-600 to-brand-500 dark:from-brand-900 dark:via-brand-800 dark:to-brand-700 px-4 pb-3 pt-[max(0.75rem,env(safe-area-inset-top))] text-white">
      <div className="mr-1 rounded-full ring-2 ring-white/40">
        <AssistantAvatar size={38} />
      </div>
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-base font-bold leading-tight">{APP_CONFIG.appName}</h1>
        <p className="flex items-center gap-1.5 truncate text-xs text-white/80">
          <span className={`h-1.5 w-1.5 rounded-full ${isTyping ? 'animate-pulse bg-amber-300' : 'bg-emerald-300'}`} />
          {isTyping ? 'Đang trả lời…' : 'Trợ lý đang trực tuyến'}
        </p>
      </div>
      <button
        type="button"
        onClick={onToggleTheme}
        className="flex h-9 w-9 items-center justify-center rounded-full bg-white/15 transition hover:bg-white/25 active:scale-95"
        aria-label={theme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
        title={theme === 'dark' ? 'Giao diện sáng' : 'Giao diện tối'}
      >
        {theme === 'dark' ? <SunIcon width={18} height={18} /> : <MoonIcon width={18} height={18} />}
      </button>
      <button
        type="button"
        onClick={onOpenPersonaPicker}
        className="flex items-center gap-1 rounded-full bg-white/15 py-1 pl-1 pr-2 transition hover:bg-white/25 active:scale-95"
        aria-label={`Tài khoản: ${persona.profile.displayName}. Bấm để đổi tài khoản mẫu`}
      >
        <PersonaAvatar initial={persona.initial} className={`${persona.avatarClass} ring-2 ring-white/60`} size={28} />
        <ChevronDownIcon width={16} height={16} />
      </button>
      <button
        type="button"
        onClick={onNewChat}
        className="flex h-9 w-9 items-center justify-center rounded-full bg-white/15 transition hover:bg-white/25 active:scale-95"
        aria-label="Cuộc trò chuyện mới"
        title="Cuộc trò chuyện mới"
      >
        <PlusIcon width={20} height={20} />
      </button>
    </header>
  );
}
