import { describe, expect, it } from 'vitest';
import type { SeedPayment } from '../data/seed';
import { dueLabel, pickReminders } from './reminders';

const pay = (recurId: string, dueDate: string, amount = 100_000): SeedPayment => ({ recurId, name: recurId, dueDate, amount });

describe('pickReminders', () => {
  const today = '2026-11-25';

  it('keeps overdue, today and the next 7 days, sorted by days left', () => {
    const items = [pay('sau-8-ngay', '2026-12-03'), pay('mai', '2026-11-26'), pay('qua-han', '2026-11-10'), pay('hom-nay', today), pay('7-ngay', '2026-12-02')];

    const result = pickReminders(items, today);

    expect(result.map((r) => [r.recurId, r.status, r.daysLeft])).toEqual([
      ['qua-han', 'overdue', -15],
      ['hom-nay', 'today', 0],
      ['mai', 'soon', 1],
      ['7-ngay', 'soon', 7],
    ]);
  });

  it('gives each occurrence its own key, so a one-off and a monthly payment of the same item differ', () => {
    const [once, monthly] = pickReminders([pay('u-abc', '2026-11-27'), pay('u-abc', '2026-11-30')], today);

    expect(once.key).toBe('u-abc#2026-11-27');
    expect(monthly.key).toBe('u-abc#2026-11-30');
  });

  it('shows a one-off payment far ahead when the window is unlimited (just added by the user)', () => {
    const [r] = pickReminders([pay('u-xa', '2027-01-15')], today, Infinity);

    expect(r).toMatchObject({ status: 'soon', daysLeft: 51 });
  });

  it('counts days across month ends', () => {
    expect(pickReminders([pay('dau-thang', '2026-12-01')], '2026-11-30')[0].daysLeft).toBe(1);
    expect(pickReminders([pay('thang-3', '2027-03-01')], '2027-02-28')[0].daysLeft).toBe(1);
  });
});

describe('dueLabel', () => {
  const label = (dueDate: string) => dueLabel(pickReminders([pay('x', dueDate)], '2026-11-25', Infinity)[0]);

  it('uses Vietnamese labels', () => {
    expect(label('2026-11-10')).toBe('Quá hạn 15 ngày');
    expect(label('2026-11-25')).toBe('Hôm nay');
    expect(label('2026-11-26')).toBe('Ngày mai');
    expect(label('2026-11-30')).toBe('Còn 5 ngày');
  });
});
