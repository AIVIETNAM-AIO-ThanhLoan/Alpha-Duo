/**
 * ĐIỂM NỐI AI DUY NHẤT.
 *
 * - Biến môi trường `VITE_API_URL` trống (mặc định) → trả lời giả lập (mock).
 * - Có `VITE_API_URL` → gọi `POST ${VITE_API_URL}/chat` (xem `callChatApi` bên dưới).
 *
 * Giao diện chỉ gọi `sendMessage`, nên khi đổi từ mock sang API thật không cần sửa gì khác.
 */
import { APP_CONFIG } from '../config';
import { getAccount } from '../data/personas';
import type { ChatMessage, MockIntent } from '../types';
import { fillTemplate, getAccountStats } from '../utils/finance';

/** Địa chỉ API (không có dấu / ở cuối). Rỗng = dùng mock. */
export const API_URL = (import.meta.env.VITE_API_URL ?? '').trim().replace(/\/+$/, '');

const API_TIMEOUT_MS = 30_000;

/**
 * Gửi lịch sử hội thoại tới trợ lý và nhận câu trả lời (markdown).
 * @param messages Toàn bộ tin nhắn, tin cuối là của người dùng
 * @param personaId Tài khoản đang chọn (userId, ví dụ "demo-minh")
 * @param image Ảnh đính kèm (data URL) của tin nhắn cuối, nếu có
 */
export async function sendMessage(messages: ChatMessage[], personaId: string, image?: string): Promise<string> {
  if (API_URL) return callChatApi(messages, personaId, image);
  return mockReply(messages, personaId, image);
}

// ---------- Gọi API thật (chỉ dùng khi có VITE_API_URL) ----------

/** Body gửi lên `POST /chat` */
export interface ChatApiRequest {
  userId: string;
  messages: { role: ChatMessage['role']; content: string }[];
  /** Ảnh đính kèm dạng data URL (JPEG đã thu nhỏ) */
  image?: string;
}

/** Body API trả về */
export interface ChatApiResponse {
  reply: string;
}

export async function callChatApi(messages: ChatMessage[], userId: string, image?: string): Promise<string> {
  const body: ChatApiRequest = {
    userId,
    // Chỉ gửi tin nhắn văn bản thường, bỏ thẻ cảnh báo và ảnh cũ
    messages: messages.filter((m) => m.kind !== 'alert').map(({ role, content }) => ({ role, content })),
    ...(image ? { image } : {}),
  };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_URL}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    if (!res.ok) throw new Error(`API lỗi ${res.status}`);
    const data = (await res.json()) as Partial<ChatApiResponse>;
    if (typeof data.reply !== 'string') throw new Error('API trả về sai định dạng');
    return data.reply;
  } finally {
    clearTimeout(timer);
  }
}

// ---------- Mock ----------

async function mockReply(messages: ChatMessage[], personaId: string, image?: string): Promise<string> {
  await wait(APP_CONFIG.mockDelayMs);

  const account = getAccount(personaId);
  const last = messages[messages.length - 1];
  const intent = detectIntent(last?.content ?? '', Boolean(image));
  const variants = account.replies[intent];
  const text = variants[Math.floor(Math.random() * variants.length)];
  // Điền số liệu thật từ giao dịch mẫu vào câu trả lời
  return fillTemplate(text, getAccountStats(account.profile, account.transactions), account.moneyUnit);
}

// ---------- Hàm hỗ trợ mock, có thể xoá khi đã có API ----------

function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function normalize(text: string) {
  return text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd');
}

function detectIntent(text: string, hasImage: boolean): MockIntent {
  if (hasImage) return 'image';
  const t = normalize(text);
  if (/hoa don|bill|bien lai/.test(t)) return 'receipt';
  if (/ghi|them khoan|\d+\s*k\b|\d{4,}/.test(t)) return 'record';
  if (/du tien|toi luong|con du|so du|con bao nhieu/.test(t)) return 'enough';
  if (/tieu|chi tieu|da chi|bao nhieu/.test(t)) return 'spending';
  if (/^(chao|hi|hello|xin chao|alo)/.test(t)) return 'greeting';
  return 'fallback';
}
