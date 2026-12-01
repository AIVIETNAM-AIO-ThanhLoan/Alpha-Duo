import { describe, expect, it } from 'vitest';
import type { SeedForecastInput, SeedRecurring } from '../data/seed';
import {
  describeAllowance,
  describeForecast,
  describeToday,
  projectBalance,
  shortDate,
  spendingAllowance,
  todayAllowance,
  type BalanceForecast,
} from './forecast';
import { formatVND } from './format';

const monthly = (name: string, amount: number, dueDay: number): SeedRecurring => ({
  recurId: name,
  name,
  amount,
  cycle: 'monthly',
  dueDay,
  active: true,
});

const input = (over: Partial<SeedForecastInput>): SeedForecastInput => ({
  asOf: '2026-11-25',
  balance: 1_000_000,
  dailyVariable: 100_000,
  nextPayday: '2026-11-30',
  recurring: [],
  expected: { runOutDate: null, shortfallAtPayday: 0 },
  ...over,
});

describe('projectBalance', () => {
  it('starts with today, then one point per day through payday', () => {
    const f = projectBalance(input({}));

    expect(f.points.map((p) => p.date)).toEqual(['2026-11-25', '2026-11-26', '2026-11-27', '2026-11-28', '2026-11-29', '2026-11-30']);
    expect(f.points[0]).toEqual({ date: '2026-11-25', balance: 1_000_000, dueItems: [] });
    expect(f.shortfallAtPayday).toBe(500_000);
    expect(f.runOutDate).toBeNull();
  });

  it('marks the first day below zero as the run-out date', () => {
    const f = projectBalance(input({ balance: 250_000 }));

    expect(f.points.find((p) => p.date === '2026-11-27')?.balance).toBe(50_000);
    expect(f.runOutDate).toBe('2026-11-28');
    expect(f.shortfallAtPayday).toBe(-250_000);
  });

  it('runs out tomorrow when the balance is already negative', () => {
    const f = projectBalance(input({ balance: -10_000 }));

    expect(f.points[0].balance).toBe(-10_000);
    expect(f.runOutDate).toBe('2026-11-26');
    expect(f.shortfallAtPayday).toBe(-510_000);
  });

  it('counts a payment due today as already paid', () => {
    const f = projectBalance(input({ recurring: [monthly('Điện', 300_000, 25)] }));

    expect(f.points.every((p) => p.dueItems.length === 0)).toBe(true);
  });

  it('moves day 31 to the last day of a 30-day month when payday is the 30th', () => {
    const f = projectBalance(input({ asOf: '2026-11-28', recurring: [monthly('Trọ', 2_000_000, 31)] }));

    const payday = f.points[f.points.length - 1];
    expect(payday.date).toBe('2026-11-30');
    expect(payday.dueItems).toEqual([{ name: 'Trọ', amount: 2_000_000 }]);
    expect(f.shortfallAtPayday).toBe(1_000_000 - 200_000 - 2_000_000);
  });

  it('crosses into the next month and uses the last day of February', () => {
    const f = projectBalance(
      input({ asOf: '2027-02-26', nextPayday: '2027-03-01', dailyVariable: 0, recurring: [monthly('Học phí', 500_000, 30)] }),
    );

    expect(f.points.map((p) => p.date)).toEqual(['2027-02-26', '2027-02-27', '2027-02-28', '2027-03-01']);
    expect(f.points.find((p) => p.date === '2027-02-28')?.dueItems).toEqual([{ name: 'Học phí', amount: 500_000 }]);
  });

  it('applies weekly payments on their weekday (Monday = 0) and skips inactive ones', () => {
    const weekly: SeedRecurring = { recurId: 'xang', name: 'Xăng', amount: 50_000, cycle: 'weekly', dueWeekday: 0, active: true };
    const off = { ...monthly('Gym', 400_000, 27), active: false };
    const f = projectBalance(input({ recurring: [weekly, off] }));

    // 30/11/2026 là thứ Hai
    expect(f.points.filter((p) => p.dueItems.length).map((p) => p.date)).toEqual(['2026-11-30']);
  });
});

describe('spendingAllowance', () => {
  const withOnce: BalanceForecast = {
    points: [
      { date: '2026-11-25', balance: 1_000_000, dueItems: [] },
      { date: '2026-11-26', balance: 700_000, dueItems: [{ name: 'Sửa xe (một lần)', amount: 200_000 }] },
      { date: '2026-11-27', balance: 600_000, dueItems: [] },
    ],
    runOutDate: null,
    shortfallAtPayday: 600_000,
  };

  it('subtracts one-off payments before payday and splits the rest per day, rounded down', () => {
    expect(spendingAllowance(withOnce)).toEqual({ fixedBeforePayday: 200_000, safeDailySpend: 400_000, shortEvenIfNoSpending: 0 });
    const odd = { ...withOnce, points: [{ ...withOnce.points[0], balance: 1_000_001 }, ...withOnce.points.slice(1)] };
    expect(spendingAllowance(odd).safeDailySpend).toBe(400_000);
  });

  it('reports what is missing even with no spending', () => {
    const f = projectBalance(input({ balance: 100_000, recurring: [monthly('Trọ', 1_800_000, 28)] }));

    expect(spendingAllowance(f)).toEqual({ fixedBeforePayday: 1_800_000, safeDailySpend: 0, shortEvenIfNoSpending: 1_700_000 });
  });

  it('works when the balance is already negative', () => {
    const f = projectBalance(input({ balance: -50_000 }));

    expect(spendingAllowance(f)).toEqual({ fixedBeforePayday: 0, safeDailySpend: 0, shortEvenIfNoSpending: 50_000 });
  });
});

describe('describeForecast and describeAllowance', () => {
  it('describes a shortfall before payday', () => {
    const d = describeForecast(projectBalance(input({ balance: 250_000 })));

    expect(d).toEqual({
      text: 'Dự báo hết tiền ngày 28/11, trước lương 2 ngày',
      short: 'Hết tiền 28/11 · trước lương 2 ngày',
      danger: true,
    });
  });

  it('describes money left at payday', () => {
    expect(describeForecast(projectBalance(input({}))).short).toBe('Đủ tới lương 30/11 · dư 500.000đ');
  });

  it('chooses the allowance sentence', () => {
    expect(describeAllowance({ fixedBeforePayday: 0, safeDailySpend: 77_857, shortEvenIfNoSpending: 0 }, formatVND)).toEqual({
      text: 'Mỗi ngày tiêu tối đa 77.857đ để đủ tới lương',
      danger: false,
    });
    expect(describeAllowance({ fixedBeforePayday: 0, safeDailySpend: 0, shortEvenIfNoSpending: 1_627_501 }, formatVND).text).toBe(
      'Không tiêu gì vẫn thiếu 1.627.501đ tới lương',
    );
    expect(describeAllowance({ fixedBeforePayday: 0, safeDailySpend: 0, shortEvenIfNoSpending: 0 }, formatVND)).toEqual({
      text: 'Từ nay tới lương không nên tiêu thêm',
      danger: true,
    });
  });

  it('formats short dates as dd/mm', () => {
    expect(shortDate('2026-12-05')).toBe('05/12');
  });
});

describe('todayAllowance and describeToday', () => {
  it('subtracts today\'s spending and never goes below zero', () => {
    expect(todayAllowance(500_118, 120_000)).toEqual({ spentToday: 120_000, leftToday: 380_118, overspentToday: 0 });
    expect(todayAllowance(500_118, 500_118)).toEqual({ spentToday: 500_118, leftToday: 0, overspentToday: 0 });
    expect(todayAllowance(500_118, 600_000)).toEqual({ spentToday: 600_000, leftToday: 0, overspentToday: 99_882 });
  });

  it('counts every dong as overspent when there is no allowance', () => {
    expect(todayAllowance(0, 80_000)).toEqual({ spentToday: 80_000, leftToday: 0, overspentToday: 80_000 });
  });

  it('shows the overspend instead of a negative amount', () => {
    expect(describeToday(todayAllowance(500_118, 600_000), formatVND)).toEqual({ text: 'Hôm nay đã tiêu vượt 99.882đ', danger: true });
    expect(describeToday(todayAllowance(104_178, 30_000), formatVND)).toEqual({ text: 'Hôm nay còn được tiêu 74.178đ', danger: false });
    expect(describeToday(todayAllowance(0, 0), formatVND)).toEqual({ text: 'Hôm nay còn được tiêu 0đ', danger: true });
  });

  it('hides the amount with the same formatter as the card', () => {
    expect(describeToday(todayAllowance(500_118, 0), () => '••••••').text).toBe('Hôm nay còn được tiêu ••••••');
  });
});
