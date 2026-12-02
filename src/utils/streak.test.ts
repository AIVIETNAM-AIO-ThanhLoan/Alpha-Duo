import { describe, expect, it } from 'vitest';
import { addressee, dayMonth, flameLit, shortMoney } from './streak';
import { parseChallengeDraft } from './suggestion';

describe('shortMoney', () => {
  it('writes small amounts for the day cells', () => {
    expect(shortMoney(45_000)).toBe('45k');
    expect(shortMoney(1_200_000)).toBe('1,2tr');
    expect(shortMoney(1_000_000)).toBe('1tr');
    expect(shortMoney(500)).toBe('500đ');
  });
});

describe('flameLit', () => {
  it('is lit only once today is kept, or when the challenge is done', () => {
    expect(flameLit({ todayStatus: 'kept', phase: 'running' })).toBe(true);
    expect(flameLit({ todayStatus: 'pending', phase: 'running' })).toBe(false);
    expect(flameLit({ todayStatus: 'missed', phase: 'running' })).toBe(false);
    expect(flameLit({ todayStatus: 'pending', phase: 'completed' })).toBe(true);
  });
});

describe('addressee', () => {
  it('uses the word from the profile', () => {
    expect(addressee('con - cô')).toBe('cô');
    expect(addressee('mình - bạn')).toBe('bạn');
    expect(addressee(undefined)).toBe('bạn');
  });
});

describe('dayMonth', () => {
  it('formats dd/mm', () => expect(dayMonth('2026-12-05')).toBe('05/12'));
});

describe('parseChallengeDraft', () => {
  const ok = { title: '7 ngày không trà sữa', keyword: 'trà sữa', targetDays: 7, dailyAmount: 45000, savedIfComplete: 315000 };

  it('keeps a well-formed draft and drops a broken one', () => {
    expect(parseChallengeDraft(ok)).toEqual(ok);
    expect(parseChallengeDraft({ ...ok, dailyAmount: '45000' })).toBeUndefined();
    expect(parseChallengeDraft(null)).toBeUndefined();
  });
});

describe('parseChallengeDraft (open-ended)', () => {
  it('accepts a streak without a number of days', () => {
    const open = { title: 'Không trà sữa', keyword: 'trà sữa', targetDays: null, dailyAmount: 47000, savedIfComplete: null };
    expect(parseChallengeDraft(open)).toEqual(open);
  });
});
