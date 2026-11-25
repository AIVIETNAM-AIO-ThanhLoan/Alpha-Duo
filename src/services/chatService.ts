/**
 * Gửi tin nhắn cho trợ lý: gọi `POST /chat` (docs/api-contract.md),
 * rơi về câu trả lời mock khi backend chưa chạy hoặc chưa đặt VITE_API_URL.
 */
import { APP_CONFIG } from '../config';
import { getAccount } from '../data/personas';
import type { DataSource, MockIntent } from '../types';
import { fillTemplate, getAccountStats } from '../utils/finance';
import { ApiError, ApiUnavailableError, apiRequest, newRequestId } from './apiClient';

export interface SendMessageInput {
  userId: string;
  message: string;
  /** null = bắt đầu cuộc trò chuyện mới */
  conversationId: string | null;
}

export interface ChatResult {
  reply: string;
  conversationId: string | null;
  source: DataSource;
}

interface ChatApiResponse {
  reply: string;
  conversationId: string;
  requestId: string;
}

export async function sendMessage(input: SendMessageInput): Promise<ChatResult> {
  try {
    return await callChatApi(input);
  } catch (err) {
    if (err instanceof ApiError && err.code === 'CONVERSATION_NOT_FOUND' && input.conversationId) {
      return callChatApi({ ...input, conversationId: null });
    }
    if (!(err instanceof ApiUnavailableError)) throw err;
  }
  return { reply: await mockReply(input.message, input.userId), conversationId: input.conversationId, source: 'mock' };
}

async function callChatApi(input: SendMessageInput): Promise<ChatResult> {
  const data = await apiRequest<ChatApiResponse>('/chat', {
    method: 'POST',
    body: {
      userId: input.userId,
      conversationId: input.conversationId,
      message: input.message,
      requestId: newRequestId(),
    },
  });
  if (typeof data?.reply !== 'string' || typeof data.conversationId !== 'string') {
    throw new ApiError(200, 'INTERNAL', 'Trợ lý trả lời sai định dạng, bạn thử lại nhé.');
  }
  return { reply: data.reply, conversationId: data.conversationId, source: 'api' };
}

// ---------- Mock: chỉ dùng khi chưa có backend ----------

async function mockReply(message: string, userId: string): Promise<string> {
  await new Promise((resolve) => setTimeout(resolve, APP_CONFIG.mockDelayMs));
  const account = getAccount(userId);
  const variants = account.replies[detectIntent(message)];
  const text = variants[Math.floor(Math.random() * variants.length)];
  return fillTemplate(text, getAccountStats(account.profile, account.transactions), account.moneyUnit);
}

function normalize(text: string) {
  return text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd');
}

function detectIntent(text: string): MockIntent {
  const t = normalize(text);
  if (/phai tra|phai dong|sap den han|tuan nay/.test(t)) return 'upcoming';
  if (/ghi|them khoan|\d+\s*k\b|\d{4,}/.test(t)) return 'record';
  if (/du tien|toi luong|con du|so du|con bao nhieu/.test(t)) return 'enough';
  if (/tieu|chi tieu|da chi|bao nhieu/.test(t)) return 'spending';
  if (/^(chao|hi|hello|xin chao|alo)/.test(t)) return 'greeting';
  return 'fallback';
}
