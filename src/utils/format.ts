const vnd = new Intl.NumberFormat('vi-VN');

export function formatVND(amount: number) {
  return `${vnd.format(amount)}đ`;
}

export function formatTime(ts: number) {
  return new Date(ts).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
}

/** Số ngày từ hôm nay tới ngày `day` gần nhất trong tháng (0 = hôm nay). */
export function daysUntil(day: number, now = new Date()) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const clamp = (y: number, m: number) => Math.min(day, new Date(y, m + 1, 0).getDate());
  let target = new Date(today.getFullYear(), today.getMonth(), clamp(today.getFullYear(), today.getMonth()));
  if (target < today) {
    const y = today.getFullYear();
    const m = today.getMonth() + 1;
    target = new Date(y, m, clamp(y, m));
  }
  return Math.round((target.getTime() - today.getTime()) / 86_400_000);
}

export function uid() {
  return Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
}
