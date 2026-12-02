/**
 * Gửi tin nhắn cho trợ lý: gọi `POST /chat` (docs/api-contract.md),
 * rơi về câu trả lời mock khi backend chưa chạy hoặc chưa đặt VITE_API_URL.
 */
import { APP_CONFIG } from '../config';
import { getAccount } from '../data/personas';
import type { DataSource, MockIntent, MockReplyKey, SuggestedChallenge, SuggestedReminder } from '../types';
import { parseChallengeDraft, parseSuggestion } from '../utils/suggestion';
import { getSeedStats } from '../data/seed';
import { fillReply } from '../utils/finance';
import { ApiError, ApiUnavailableError, userRequest, newRequestId } from './apiClient';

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
  suggestion?: SuggestedReminder;
  challengeDraft?: SuggestedChallenge;
}

interface ChatApiResponse {
  reply: string;
  conversationId: string;
  requestId: string;
  suggestedReminder?: unknown;
  suggestedChallenge?: unknown;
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
  const data = await userRequest<ChatApiResponse>(input.userId, '/chat', {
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
  return {
    reply: data.reply,
    conversationId: data.conversationId,
    source: 'api',
    suggestion: parseSuggestion(data.suggestedReminder),
    challengeDraft: parseChallengeDraft(data.suggestedChallenge),
  };
}

// ---------- Mock: chỉ dùng khi chưa có backend ----------

async function mockReply(message: string, userId: string): Promise<string> {
  await new Promise((resolve) => setTimeout(resolve, APP_CONFIG.mockDelayMs));
  const account = getAccount(userId);
  const stats = getSeedStats(userId);
  const intent = detectIntent(message);
  // Không có số chuẩn thì không trả lời bằng số, tránh hiện số khác thẻ tóm tắt.
  const key: MockReplyKey = !stats ? 'fallback' : intent === 'enough' && stats.runOutDate ? 'short' : intent;
  const variants = account.replies[key];
  const text = variants[Math.floor(Math.random() * variants.length)];
  return stats ? fillReply(text, stats, account.moneyUnit) : text;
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
  if (/du tien|toi luong|con du|so du|con bao nhieu|het tien/.test(t)) return 'enough';
  if (/tieu|chi tieu|da chi|bao nhieu/.test(t)) return 'spending';
  if (/^(chao|hi|hello|xin chao|alo)/.test(t)) return 'greeting';
  return 'fallback';
}
