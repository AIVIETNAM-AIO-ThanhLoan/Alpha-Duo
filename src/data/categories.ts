/** Danh mục chi tiêu – hằng số dùng chung cho giao diện và dữ liệu. */
export const CATEGORIES = [
  { id: 'food', label: 'Ăn uống', icon: '🍜' },
  { id: 'transport', label: 'Di chuyển', icon: '🛵' },
  { id: 'shopping', label: 'Mua sắm', icon: '🛍️' },
  { id: 'bills', label: 'Hoá đơn', icon: '🧾' },
  { id: 'entertainment', label: 'Giải trí', icon: '🎬' },
  { id: 'health', label: 'Sức khoẻ', icon: '💊' },
  { id: 'family', label: 'Gia đình', icon: '👨‍👩‍👧' },
  { id: 'income', label: 'Thu nhập', icon: '💰' },
  { id: 'other', label: 'Khác', icon: '📦' },
] as const;

export type Category = (typeof CATEGORIES)[number];
export type CategoryId = Category['id'];

export function getCategory(id: CategoryId): Category {
  return CATEGORIES.find((c) => c.id === id) ?? CATEGORIES[CATEGORIES.length - 1];
}
