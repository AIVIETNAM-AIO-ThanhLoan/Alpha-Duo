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

export interface ChatMessage {
  id: string;
  role: Role;
  content: string;
  /** Data URL của ảnh người dùng gửi */
  image?: string;
  createdAt: number;
  kind?: 'text' | 'alert';
  alert?: AlertData;
  /** Đã bấm hành động trên thẻ cảnh báo chưa */
  resolved?: boolean;
}

export type MockIntent = 'spending' | 'record' | 'enough' | 'receipt' | 'image' | 'greeting' | 'fallback';

export interface Persona {
  id: string;
  name: string;
  age: number;
  job: string;
  /** Chữ cái hiển thị trong avatar */
  initial: string;
  /** Lớp Tailwind cho nền avatar */
  avatarClass: string;
  balance: number;
  /** Ngày nhận lương/trợ cấp trong tháng (1–31) */
  payday: number;
  paydayLabel: string;
  spentThisMonth: number;
  /** Lời chào trên màn hình trống */
  greeting: string;
  /** Câu gợi ý riêng cho tài khoản */
  suggestions: string[];
  /** Câu trả lời mock theo ý định – mỗi ý định có vài biến thể */
  replies: Record<MockIntent, string[]>;
}
