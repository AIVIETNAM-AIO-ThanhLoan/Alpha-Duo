import { APP_CONFIG } from '../config';
import type { ChatMessage } from '../types';

const historyKey = (personaId: string) => `${APP_CONFIG.storageKeyPrefix}:history:${personaId}`;
const personaKey = `${APP_CONFIG.storageKeyPrefix}:persona`;

export function loadHistory(personaId: string): ChatMessage[] {
  try {
    const raw = localStorage.getItem(historyKey(personaId));
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveHistory(personaId: string, messages: ChatMessage[]) {
  try {
    localStorage.setItem(historyKey(personaId), JSON.stringify(messages));
  } catch {
    // Có thể vượt dung lượng khi có nhiều ảnh – thử lưu bản không có ảnh
    try {
      const slim = messages.map(({ image, ...m }) => (image ? { ...m, content: m.content || '[Ảnh]' } : m));
      localStorage.setItem(historyKey(personaId), JSON.stringify(slim));
    } catch {
      /* bỏ qua */
    }
  }
}

export function clearHistory(personaId: string) {
  try {
    localStorage.removeItem(historyKey(personaId));
  } catch {
    /* bỏ qua */
  }
}

export function loadPersonaId(): string | null {
  try {
    return localStorage.getItem(personaKey);
  } catch {
    return null;
  }
}

export function savePersonaId(id: string) {
  try {
    localStorage.setItem(personaKey, id);
  } catch {
    /* bỏ qua */
  }
}
