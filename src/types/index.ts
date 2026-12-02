import type { Contact, Transaction, UserProfile } from './models';

export type Role = 'user' | 'assistant';

export interface AlertAction {
  label: string;
  /** primary = nút nổi bật, secondary = nút phụ */
  variant: 'primary' | 'secondary';
  /** Câu sẽ được gửi như tin nhắn của người dùng khi bấm nút (tạm thời). */
  reply?: string;
}

export interface AlertData {
  title: string;
  description: string;
  level: 'warning' | 'danger';
  actions: [AlertAction, AlertAction];
}

/** Lời nhắc trợ lý gợi ý (`suggestedReminder` của `POST /chat`). Chưa lưu cho tới khi người dùng bấm. */
export interface SuggestedReminder {
  name: string;
  /** Đồng */
  amount: number;
  /** YYYY-MM-DD */
  dueDate: string;
  kind: 'pay' | 'collect';
}

/** Bản nháp thử thách trợ lý soạn (`suggestedChallenge` của `POST /chat`). Chưa tạo cho tới khi bấm "Bắt đầu". */
export interface SuggestedChallenge {
  title: string;
  keyword: string;
  /** null: chuỗi không giới hạn ngày */
  targetDays: number | null;
  /** Đồng */
  dailyAmount: number;
  /** Đồng; null khi không giới hạn ngày */
  savedIfComplete: number | null;
}

export type ChallengeDayResult = 'kept' | 'rescued' | 'missed' | 'pending' | 'upcoming';

/** Thử thách giữ chuỗi, theo `GET /users/{userId}/challenge` (docs/api-contract.md mục 3d). Số do backend tính. */
export interface Challenge {
  challengeId: string;
  title: string;
  keyword: string;
  dailyAmount: number;
  /** null: chuỗi không giới hạn, giữ được bao nhiêu ngày đếm bấy nhiêu */
  targetDays: number | null;
  startDate: string;
  endDate: string | null;
  phase: 'running' | 'completed' | 'ended';
  streak: number;
  bestStreak: number;
  heldDays: number;
  savedSoFar: number;
  savedIfComplete: number | null;
  daysLeft: number | null;
  todayStatus: 'kept' | 'missed' | 'pending';
  rescuesLeft: number;
  canRescueYesterday: boolean;
  days: { date: string; result: ChallengeDayResult; amount: number }[];
  /** Câu chúc ngắn, chỉ có sau khi ghi nhận */
  message?: string | null;
}

export interface ChatMessage {
  id: string;
  role: Role;
  content: string;
  createdAt: number;
  kind?: 'text' | 'alert';
  alert?: AlertData;
  /** Đã bấm hành động trên thẻ cảnh báo chưa */
  resolved?: boolean;
  suggestion?: SuggestedReminder;
  /** UUID cố định cho lần tạo lời nhắc từ gợi ý này: bấm hai lần cũng chỉ tạo một */
  suggestionRequestId?: string;
  suggestionState?: 'saved' | 'dismissed';
  challengeDraft?: SuggestedChallenge;
  /** UUID cố định cho lần bấm "Bắt đầu": bấm lại sau lỗi mạng cũng chỉ tạo một thử thách */
  challengeRequestId?: string;
  challengeState?: 'started' | 'dismissed';
}

export type MockIntent = 'spending' | 'enough' | 'upcoming' | 'greeting' | 'fallback';
/** `short` = hỏi đủ tiền nhưng dự báo hết tiền trước lương: trả lời nghiêm túc, không đùa. */
export type MockReplyKey = MockIntent | 'short';

/** Nguồn dữ liệu đang hiển thị: backend thật hay dữ liệu thử ở máy. */
export type DataSource = 'api' | 'mock';

/** Số liệu thẻ tóm tắt – theo `GET /users/{userId}/summary` (docs/api-contract.md). */
export interface AccountSummary {
  balance: number;
  spentThisMonth: number;
  payday: number;
  /** YYYY-MM-DD */
  nextPayday: string;
  daysToPayday: number;
  /** Các trường dưới chỉ có khi lấy từ backend (`GET /summary`) */
  /** Thời điểm tính, +07:00 */
  asOf?: string;
  /** Ngày hết tiền (YYYY-MM-DD); null nếu đủ tới lương */
  brokeDate?: string | null;
  /** Số dư cuối ngày lương, trước khi nhận lương (đồng); âm là thiếu */
  shortfallAtPayday?: number;
  /** Số dư cuối mỗi ngày, từ hôm nay tới ngày lương; cùng công thức với tool runway */
  points?: { date: string; balance: number; dueItems: { name: string; amount: number }[] }[];
  /** Khoản cố định từ ngày mai tới hết ngày lương (đồng) */
  fixedBeforePayday?: number;
  /** Mỗi ngày tiêu tối đa để không hết tiền trước lương (đồng); 0 nếu không đủ */
  safeDailySpend?: number;
  /** Không tiêu gì vẫn thiếu bao nhiêu tới lương (đồng); 0 nếu đủ */
  shortEvenIfNoSpending?: number;
  /** Chi không cố định trong hôm nay (đồng); hôm nay theo DEMO_TODAY của backend */
  spentToday?: number;
  /** Hôm nay còn được tiêu bao nhiêu (đồng), nhỏ nhất là 0 */
  leftToday?: number;
  /** Hôm nay đã tiêu vượt mức bao nhiêu (đồng); 0 nếu chưa vượt */
  overspentToday?: number;
}

/** Tài khoản mẫu = dữ liệu (theo mô hình DynamoDB) + phần hiển thị/giọng trả lời mock. */
export interface DemoAccount {
  userId: string;
  /** Chữ cái hiển thị trong avatar */
  initial: string;
  /** Lớp Tailwind cho nền avatar */
  avatarClass: string;
  /** Nhãn cho ngày nhận tiền, ví dụ "Ngày nhận lương" */
  paydayLabel: string;
  /** Lời chào trên màn hình trống */
  greeting: string;
  /** Câu gợi ý riêng cho tài khoản */
  suggestions: string[];
  /**
   * Câu trả lời mock theo ý định. Chỗ trống ({balance}, {spent}, ...) được điền bằng số chuẩn
   * trong seed, xem `fillReply` trong utils/finance.ts.
   */
  replies: Record<MockReplyKey, string[]>;
  /** Tiêu đề thẻ nhắc thanh toán. `overdue` không đùa, không emoji (luật 4 của prompt). */
  reminderTitles: { soon: string; overdue: string; done: string };
  /** Cách viết đơn vị tiền khi điền vào câu trả lời: "đ" hoặc "đồng" */
  moneyUnit: 'đ' | 'đồng';
  profile: UserProfile;
  contacts: Contact[];
  /** Giao dịch, sắp xếp từ mới tới cũ */
  transactions: Transaction[];
}

export type { Contact, Transaction, UserProfile } from './models';
