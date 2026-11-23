/**
 * Hàm tạo khoá PK/SK cho bảng DynamoDB `ViBan`.
 * Mọi bản ghi của một người dùng chung PK = USER#<userId>, phân biệt bằng tiền tố SK.
 */
import type { Contact, EntityType, MessageRecord, RiskAlert, Transaction, UserProfile } from './models';

export const TABLE_NAME = 'ViBan';

export const SK_PREFIX = {
  PROFILE: 'PROFILE',
  TX: 'TX#',
  CONTACT: 'CONTACT#',
  CONV: 'CONV#',
  ALERT: 'ALERT#',
} as const;

/** Ký tự đứng sau mọi ký tự dùng trong khoá (theo thứ tự byte) – dùng làm cận trên khi truy vấn khoảng. */
const HIGH = '￿';

export interface Keys {
  PK: string;
  SK: string;
}

export const userPK = (userId: string) => `USER#${userId}`;

export const profileSK = () => SK_PREFIX.PROFILE;

export const txSK = (occurredAt: string, txId: string) => `${SK_PREFIX.TX}${occurredAt}#${txId}`;

/**
 * Cận cho truy vấn giao dịch trong khoảng thời gian: `SK BETWEEN :from AND :to`.
 * Cận trên được nối thêm ký tự lớn nhất để không bỏ sót giao dịch có `occurredAt` đúng bằng `to`
 * (vì SK còn có hậu tố `#<txId>`).
 */
export const txRange = (fromIso: string, toIso: string) => ({
  from: `${SK_PREFIX.TX}${fromIso}`,
  to: `${SK_PREFIX.TX}${toIso}${HIGH}`,
});

export const contactSK = (contactId: string) => `${SK_PREFIX.CONTACT}${contactId}`;

/** Tiền tố để lấy toàn bộ tin nhắn của một cuộc chat: `begins_with(SK, :prefix)` */
export const convPrefix = (convId: string) => `${SK_PREFIX.CONV}${convId}#`;

export const messageSK = (convId: string, createdAt: string) => `${convPrefix(convId)}MSG#${createdAt}`;

export const alertSK = (createdAt: string, alertId: string) => `${SK_PREFIX.ALERT}${createdAt}#${alertId}`;

// ---------- Ghép model + khoá thành item hoàn chỉnh ----------

export type Item<T> = Keys & { entityType: EntityType } & T;

export const profileItem = (userId: string, p: UserProfile): Item<UserProfile> => ({
  PK: userPK(userId),
  SK: profileSK(),
  entityType: 'PROFILE',
  ...p,
});

export const txItem = (userId: string, t: Transaction): Item<Transaction> => ({
  PK: userPK(userId),
  SK: txSK(t.occurredAt, t.txId),
  entityType: 'TX',
  ...t,
});

export const contactItem = (userId: string, c: Contact): Item<Contact> => ({
  PK: userPK(userId),
  SK: contactSK(c.contactId),
  entityType: 'CONTACT',
  ...c,
});

export const messageItem = (userId: string, m: MessageRecord): Item<MessageRecord> => ({
  PK: userPK(userId),
  SK: messageSK(m.convId, m.createdAt),
  entityType: 'MSG',
  ...m,
});

export const alertItem = (userId: string, a: RiskAlert): Item<RiskAlert> => ({
  PK: userPK(userId),
  SK: alertSK(a.createdAt, a.alertId),
  entityType: 'ALERT',
  ...a,
});
