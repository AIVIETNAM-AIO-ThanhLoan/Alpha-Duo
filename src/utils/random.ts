/** Bộ sinh số ngẫu nhiên có seed (mulberry32) – cùng seed luôn ra cùng dãy số. */
export function seededRandom(seed: string) {
  let h = 1779033703 ^ seed.length;
  for (let i = 0; i < seed.length; i++) {
    h = Math.imul(h ^ seed.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  let a = h >>> 0;
  const next = () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return {
    next,
    int: (min: number, max: number) => Math.floor(next() * (max - min + 1)) + min,
    /** Số tiền ngẫu nhiên, làm tròn tới `step` đồng */
    money: (min: number, max: number, step = 1000) => Math.round((next() * (max - min) + min) / step) * step,
    pick: <T,>(items: readonly T[], weight: (t: T) => number = () => 1): T => {
      const total = items.reduce((s, t) => s + weight(t), 0);
      let r = next() * total;
      for (const t of items) {
        r -= weight(t);
        if (r <= 0) return t;
      }
      return items[items.length - 1];
    },
  };
}
