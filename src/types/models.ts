/**
 * Kiểu dữ liệu cho các bản ghi trong bảng DynamoDB `ViBan` (single-table design).
 * Các kiểu ở đây KHÔNG chứa PK/SK – khoá được tạo bằng hàm trong `./keys.ts`.
 * Xem giải thích chi tiết trong docs/data-model.md.
 *
 * Quy ước:
 * - Tiền: số nguyên, đơn vị đồng (VND), luôn dương; chiều tiền do `type` quyết định.
 * - Thời gian: chuỗi ISO 8601 UTC, ví dụ "2026-11-20T03:15:00.000Z".
 */
import type { CategoryId } from '../data/categories';

export type ISODateString = string;

// ---------- Hồ sơ người dùng: PK = USER#<userId>, SK = PROFILE ----------

export interface WritingStyle {
  /** Mức trang trọng khi nhắn tin */
  tone: 'casual' | 'neutral' | 'polite';
  /** Cách xưng hô, ví dụ "mình - bạn", "con - cô" */
  addressing: string;
  usesEmoji: boolean;
  usesAbbreviations: boolean;
  /** Độ dài trung bình một tin nhắn (số ký tự) */
  avgMessageLength: number;
  /** Một vài cụm từ hay dùng – để sau này so khớp văn phong */
  typicalPhrases: string[];
}

export interface SpendingHabits {
  /** Các danh mục chi nhiều nhất, xếp giảm dần */
  topCategories: CategoryId[];
  /** Chi tiêu trung bình mỗi ngày (đồng) */
  avgDailySpend: number;
  /** Khoản chi lớn nhất thường gặp (đồng) */
  typicalMaxTx: number;
  /** Khung giờ hay giao dịch [giờ bắt đầu, giờ kết thúc], giờ Việt Nam */
  activeHours: [number, number];
}

export interface UserProfile {
  displayName: string;
  age: number;
  occupation: string;
  /** Số dư hiện tại (đồng) */
  balance: number;
  /** Ngày nhận lương/trợ cấp trong tháng (1–31) */
  payday: number;
  /** Thu nhập hằng tháng (đồng) */
  monthlyIncome: number;
  /** Tài khoản mẫu dùng cho demo */
  isDemo: boolean;
  writingStyle: WritingStyle;
  spendingHabits: SpendingHabits;
  /** Tâm trạng gần nhất trợ lý nhận ra, ví dụ "vui", "lo lắng" */
  recentMood: string;
  moodUpdatedAt: ISODateString;
}

// ---------- Giao dịch: PK = USER#<userId>, SK = TX#<occurredAt>#<txId> ----------

export type TransactionType = 'income' | 'expense' | 'transfer';
export type TransactionSource = 'chat' | 'receipt' | 'transfer_screen' | 'seed';
export type TransactionStatus = 'completed' | 'pending_review' | 'held' | 'cancelled';

export interface Transaction {
  txId: string;
  /** Thời điểm phát sinh – cũng là một phần của SK */
  occurredAt: ISODateString;
  type: TransactionType;
  /** Số tiền (đồng), luôn dương */
  amount: number;
  category: CategoryId;
  /** Người nhận (chỉ có với `transfer`) */
  contactId?: string;
  merchant?: string;
  note?: string;
  source: TransactionSource;
  status: TransactionStatus;
}

// ---------- Người nhận: PK = USER#<userId>, SK = CONTACT#<contactId> ----------

export interface Contact {
  contactId: string;
  name: string;
  accountNumber: string;
  bankName: string;
  /** Quan hệ với người dùng, ví dụ "mẹ", "bạn cùng phòng" */
  relation: string;
  /** Người nhận quen, tin cậy */
  isTrusted: boolean;
}

// ---------- Tin nhắn: PK = USER#<userId>, SK = CONV#<convId>#MSG#<createdAt> ----------

export interface MessageRecord {
  convId: string;
  createdAt: ISODateString;
  role: 'user' | 'assistant';
  content: string;
  /** Key của ảnh trên S3 (không lưu ảnh trong DynamoDB) */
  imageKey?: string;
  /** Tâm trạng nhận ra từ tin nhắn của người dùng */
  detectedMood?: string;
}

// ---------- Cảnh báo rủi ro: PK = USER#<userId>, SK = ALERT#<createdAt>#<alertId> ----------

export type RiskAction = 'allowed' | 'asked' | 'held' | 'cancelled';

export interface RiskAlert {
  alertId: string;
  createdAt: ISODateString;
  /** Giao dịch bị đánh giá */
  txId: string;
  /** Điểm rủi ro 0–100 */
  riskScore: number;
  /** Lý do, ví dụ "Người nhận mới", "Số tiền lớn bất thường" */
  reasons: string[];
  action: RiskAction;
  /** Câu trả lời của người dùng khi được hỏi lại */
  userResponse?: string;
  /** Mức giống văn phong thường ngày của người dùng, 0–100 */
  styleMatch: number;
}

/** Tên loại bản ghi – lưu kèm trong thuộc tính `entityType` của item để dễ lọc. */
export type EntityType = 'PROFILE' | 'TX' | 'CONTACT' | 'MSG' | 'ALERT';
