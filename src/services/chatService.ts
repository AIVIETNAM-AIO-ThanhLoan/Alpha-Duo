/**
 * ĐIỂM NỐI AI DUY NHẤT.
 *
 * Hiện tại hàm `sendMessage` trả lời giả lập (mock). Khi có backend/AI thật,
 * chỉ cần thay phần thân hàm bằng lời gọi API, ví dụ:
 *
 *   const res = await fetch('/api/chat', {
 *     method: 'POST',
 *     headers: { 'Content-Type': 'application/json' },
 *     body: JSON.stringify({ messages, personaId, image }),
 *   });
 *   if (!res.ok) throw new Error('Lỗi máy chủ');
 *   const data = await res.json();
 *   return data.reply as string;
 *
 * Giao diện không cần sửa gì thêm.
 */
import { APP_CONFIG } from '../config';
import { getPersona } from '../data/personas';
import type { ChatMessage, MockIntent } from '../types';

/**
 * Gửi lịch sử hội thoại tới trợ lý và nhận câu trả lời (markdown).
 * @param messages Toàn bộ tin nhắn, tin cuối là của người dùng
 * @param personaId Tài khoản mẫu đang chọn
 * @param image Ảnh đính kèm (data URL) của tin nhắn cuối, nếu có
 */
export async function sendMessage(messages: ChatMessage[], personaId: string, image?: string): Promise<string> {
  await wait(APP_CONFIG.mockDelayMs);

  const persona = getPersona(personaId);
  const last = messages[messages.length - 1];
  const intent = detectIntent(last?.content ?? '', Boolean(image));
  const variants = persona.replies[intent];
  return variants[Math.floor(Math.random() * variants.length)];
}

// ---------- Phần dưới chỉ phục vụ mock, có thể xoá khi nối AI ----------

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
