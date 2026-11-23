/** Cấu hình chung của app – đổi tên, mô tả ở đây. */
export const APP_CONFIG = {
  appName: 'Ví Bạn',
  assistantName: 'Trợ lý Ví Bạn',
  tagline: 'Trợ lý tài chính cá nhân',
  /** Đổi tài khoản mẫu thì xoá cuộc trò chuyện hiện tại và bắt đầu lại với lời chào mới. */
  clearChatOnPersonaSwitch: true,
  /** Thời gian giả lập trợ lý "suy nghĩ" (ms). */
  mockDelayMs: 1000,
  /** Từ khoá kích hoạt thẻ cảnh báo demo. */
  alertTriggerKeyword: 'thử cảnh báo',
  /** Ảnh người dùng gửi được thu nhỏ trước khi lưu để không vượt giới hạn localStorage. */
  imageMaxSize: 1024,
  imageQuality: 0.8,
  storageKeyPrefix: 'viban',
} as const;
