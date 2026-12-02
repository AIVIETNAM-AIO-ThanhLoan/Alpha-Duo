import { describe, expect, it } from 'vitest';
import { parseSuggestion } from './suggestion';

const ok = { name: 'Đòi tiền đi ăn', amount: 900000, dueDate: '2026-11-26', kind: 'collect' };

describe('parseSuggestion', () => {
  it('keeps a well-formed suggestion', () => {
    expect(parseSuggestion(ok)).toEqual(ok);
  });

  it('ignores a missing or malformed one instead of breaking the reply', () => {
    expect(parseSuggestion(undefined)).toBeUndefined();
    expect(parseSuggestion(null)).toBeUndefined();
    expect(parseSuggestion({ ...ok, amount: '900000' })).toBeUndefined();
    expect(parseSuggestion({ ...ok, amount: 1.5 })).toBeUndefined();
    expect(parseSuggestion({ ...ok, dueDate: '26/11' })).toBeUndefined();
    expect(parseSuggestion({ ...ok, kind: 'gift' })).toBeUndefined();
  });
});
