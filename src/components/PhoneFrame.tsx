import type { ReactNode } from 'react';

/** Điện thoại: full màn hình. Máy tính: khung ~420px ở giữa. */
export default function PhoneFrame({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-[100dvh] w-full items-center justify-center bg-surface sm:bg-gradient-to-br sm:from-brand-softer sm:via-surface sm:to-brand-soft dark:sm:from-[#1A0F18] dark:sm:to-[#0D0C10] sm:p-6">
      <div className="relative flex h-full w-full flex-col overflow-hidden bg-surface sm:h-[min(880px,100%)] sm:max-w-[420px] sm:rounded-[2.25rem] sm:border-[6px] sm:border-card dark:sm:border-[#2A2731] sm:shadow-[0_24px_60px_-12px_rgba(165,0,100,0.25)] dark:sm:shadow-[0_24px_60px_-12px_rgba(0,0,0,0.6)]">
        {children}
      </div>
    </div>
  );
}
