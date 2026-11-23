import { useCallback, useEffect, useState } from 'react';
import { APP_CONFIG } from '../config';

export type Theme = 'light' | 'dark';

const KEY = `${APP_CONFIG.storageKeyPrefix}:theme`;
const media = () => window.matchMedia('(prefers-color-scheme: dark)');

function readSaved(): Theme | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === 'light' || v === 'dark' ? v : null;
  } catch {
    return null;
  }
}

function apply(theme: Theme) {
  document.documentElement.classList.toggle('dark', theme === 'dark');
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#4D002F' : '#A50064');
}

/**
 * Theme sáng/tối. Chưa chọn thì theo cài đặt hệ thống (và tự đổi theo khi hệ thống đổi);
 * đã bấm chọn thì ghi nhớ trong localStorage.
 */
export function useTheme() {
  const [theme, setTheme] = useState<Theme>(() => readSaved() ?? (media().matches ? 'dark' : 'light'));

  useEffect(() => apply(theme), [theme]);

  useEffect(() => {
    const mq = media();
    const onChange = (e: MediaQueryListEvent) => {
      if (!readSaved()) setTheme(e.matches ? 'dark' : 'light');
    };
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  const toggle = useCallback(() => {
    setTheme((t) => {
      const next = t === 'dark' ? 'light' : 'dark';
      try {
        localStorage.setItem(KEY, next);
      } catch {
        /* bỏ qua */
      }
      return next;
    });
  }, []);

  return { theme, toggle };
}
