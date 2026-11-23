/**
 * Xuất dữ liệu 3 tài khoản mẫu thành các item DynamoDB (có PK/SK) vào scripts/seed-data.json.
 * Chạy: npm run seed:export
 *
 * Dữ liệu được sinh từ src/data/personas.ts với ngày tháng tính lùi từ thời điểm chạy,
 * giống hệt dữ liệu giao diện đang hiển thị trong cùng ngày.
 */
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { buildDemoAccounts } from '../src/data/personas';
import { contactItem, profileItem, TABLE_NAME, txItem } from '../src/types/keys';

const now = new Date();
const accounts = buildDemoAccounts(now);

const items = accounts.flatMap((a) => [
  profileItem(a.userId, a.profile),
  ...a.contacts.map((c) => contactItem(a.userId, c)),
  ...a.transactions.map((t) => txItem(a.userId, t)),
]);

const out = {
  tableName: TABLE_NAME,
  generatedAt: now.toISOString(),
  note: 'Dữ liệu giả cho 3 tài khoản demo. Mỗi phần tử trong items là một item DynamoDB (định dạng JSON thường, dùng với DynamoDBDocumentClient).',
  counts: Object.fromEntries(
    accounts.map((a) => [a.userId, { contacts: a.contacts.length, transactions: a.transactions.length }]),
  ),
  items,
};

// npm luôn chạy script ở thư mục gốc dự án
const target = resolve(process.cwd(), 'scripts/seed-data.json');
writeFileSync(target, JSON.stringify(out, null, 2) + '\n');
console.log(`Đã ghi ${items.length} item vào scripts/seed-data.json`);
