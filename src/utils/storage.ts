import { APP_CONFIG } from '../config';
import type { ChatMessage } from '../types';

const historyKey = (personaId: string) => `${APP_CONFIG.storageKeyPrefix}:history:${personaId}`;
const personaKey = `${APP_CONFIG.storageKeyPrefix}:persona`;
const conversationKey = (personaId: string) => `${APP_CONFIG.storageKeyPrefix}:conversation:${personaId}`;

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
    /* bỏ qua */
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

/** Mã cuộc trò chuyện do backend cấp, lưu theo tài khoản. */
export function loadConversationId(personaId: string): string | null {
  try {
    return localStorage.getItem(conversationKey(personaId));
  } catch {
    return null;
  }
}

export function saveConversationId(personaId: string, id: string | null) {
  try {
    if (id) localStorage.setItem(conversationKey(personaId), id);
    else localStorage.removeItem(conversationKey(personaId));
  } catch {
    /* bỏ qua */
  }
}
