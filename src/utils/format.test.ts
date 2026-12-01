import { describe, expect, it } from 'vitest';
import { daysUntil, formatTime, formatVND, uid } from './format';

describe('formatVND', () => {
  it('uses dots as thousand separators and the đ sign', () => {
    expect(formatVND(272_499)).toBe('272.499đ');
    expect(formatVND(1_000_000_000)).toBe('1.000.000.000đ');
    expect(formatVND(0)).toBe('0đ');
  });

  it('keeps the minus sign for negative amounts', () => {
    expect(formatVND(-2_406_071)).toBe('-2.406.071đ');
  });
});

describe('formatTime', () => {
  it('shows 24-hour time with two digits', () => {
    expect(formatTime(new Date(2026, 10, 25, 9, 5).getTime())).toBe('09:05');
    expect(formatTime(new Date(2026, 10, 25, 21, 30).getTime())).toBe('21:30');
  });
});

describe('daysUntil', () => {
  it('is 0 on the day itself and counts forward within the month', () => {
    expect(daysUntil(25, new Date(2026, 10, 25, 23, 59))).toBe(0);
    expect(daysUntil(30, new Date(2026, 10, 25))).toBe(5);
  });

  it('rolls over to next month once the day has passed', () => {
    expect(daysUntil(5, new Date(2026, 10, 25))).toBe(10);
  });

  it('uses the last day of a short month for day 31', () => {
    expect(daysUntil(31, new Date(2026, 10, 25))).toBe(5); // 30/11
    expect(daysUntil(31, new Date(2027, 1, 20))).toBe(8); // 28/02/2027
  });

  it('crosses the year end', () => {
    expect(daysUntil(5, new Date(2026, 11, 28))).toBe(8); // 05/01/2027
  });
});

describe('uid', () => {
  it('returns different ids', () => {
    expect(new Set(Array.from({ length: 50 }, uid)).size).toBe(50);
  });
});
