import { useState } from 'react';
import { describeAllowance, describeForecast, shortDate, type BalanceForecast, type ForecastPoint, type SpendingAllowance } from '../utils/forecast';
import { formatVND } from '../utils/format';

interface Props {
  forecast: BalanceForecast;
  /** Mức tiêu tối đa mỗi ngày tới lương */
  allowance: SpendingAllowance;
  /** Ngày dữ liệu được tính (YYYY-MM-DD) */
  asOf: string;
  /** Số liệu tính từ dữ liệu mẫu ở máy, không phải từ backend */
  sample: boolean;
}

const W = 320;
const H = 140;
const PAD = { left: 2, right: 2, top: 20, bottom: 30 };
const GAP = 2;
const RADIUS = 3;

// Đã kiểm bằng validate_palette (dataviz): cặp màu phân biệt được cả với người mù màu, trên nền sáng và tối.
const POSITIVE = 'fill-brand-accent dark:fill-[#D94C97]';
const NEGATIVE = 'fill-warn-600 dark:fill-warn-500';

/** Cột từ đường 0 tới số dư, chỉ bo góc ở đầu cột (phía giá trị). */
function barPath(x: number, w: number, zeroY: number, endY: number): string {
  const r = Math.min(RADIUS, w / 2, Math.abs(endY - zeroY));
  const s = endY <= zeroY ? 1 : -1;
  return `M${x},${zeroY} V${endY + s * r} Q${x},${endY} ${x + r},${endY} H${x + w - r} Q${x + w},${endY} ${x + w},${endY + s * r} V${zeroY} Z`;
}

const signedVND = (n: number) => (n < 0 ? `−${formatVND(-n)}` : formatVND(n));

function dayLabel(p: ForecastPoint, index: number): string {
  const due = p.dueItems.map((d) => `${d.name} ${formatVND(d.amount)}`).join(', ');
  const head = index === 0 ? `Hôm nay ${shortDate(p.date)}` : `Cuối ngày ${shortDate(p.date)}`;
  return `${head}: số dư ${signedVND(p.balance)}${due ? `. Trả ${due}` : ''}`;
}

/**
 * Số dư dự báo cuối mỗi ngày tới ngày lương, mỗi ngày một cột.
 * Cột trên đường 0 là còn tiền, dưới đường 0 là đã âm; chấm dưới cột là ngày trả khoản cố định.
 * Chạm hoặc rê chuột vào cột để xem số của ngày đó.
 */
export default function BalanceForecastChart({ forecast, allowance, asOf, sample }: Props) {
  const { points, runOutDate } = forecast;
  const [active, setActive] = useState<number | null>(null);

  const values = points.map((p) => p.balance);
  const yMax = Math.max(...values, 0);
  const yMin = Math.min(...values, 0);
  const span = yMax - yMin || 1;
  const y = (v: number) => PAD.top + ((yMax - v) / span) * (H - PAD.top - PAD.bottom);
  const zeroY = y(0);
  const slot = (W - PAD.left - PAD.right) / points.length;
  const barW = Math.max(slot - GAP, 2);
  const slotX = (i: number) => PAD.left + i * slot;
  const center = (i: number) => slotX(i) + slot / 2;

  const first = points[0];
  const lastIndex = points.length - 1;
  const last = points[lastIndex];
  const runOutIndex = runOutDate ? points.findIndex((p) => p.date === runOutDate) : -1;
  const summary = describeForecast(forecast).text;
  // Nhãn dưới trục chỉ ở hôm nay, ngày hết tiền và ngày lương
  const axisLabels = [0, runOutIndex, lastIndex].filter((i, k, all) => i >= 0 && all.indexOf(i) === k);
  const axisText = (i: number) => (i === 0 ? 'Hôm nay' : i === lastIndex ? `Lương ${shortDate(last.date)}` : shortDate(points[i].date));

  return (
    <figure className="rounded-xl bg-surface px-2.5 pb-2 pt-2.5">
      <div className="mb-2 grid grid-cols-2 gap-2 px-0.5">
        <Headline label={`Hôm nay ${shortDate(first.date)}`} value={formatVND(first.balance)} />
        <Headline
          label={`Ngày lương ${shortDate(last.date)}`}
          value={last.balance < 0 ? `Thiếu ${formatVND(-last.balance)}` : `Dư ${formatVND(last.balance)}`}
          danger={last.balance < 0}
        />
      </div>
      <AllowanceNote allowance={allowance} />

      <div className="relative">
        {active !== null && <Tooltip point={points[active]} isToday={active === 0} leftPct={(center(active) / W) * 100} />}
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="block h-auto w-full touch-pan-y"
          role="img"
          aria-label={summary}
          onPointerLeave={() => setActive(null)}
        >
          {points.map((p, i) => (
            <path
              key={p.date}
              d={barPath(slotX(i) + GAP / 2, barW, zeroY, y(p.balance))}
              className={`${p.balance < 0 ? NEGATIVE : POSITIVE} transition-opacity ${active !== null && active !== i ? 'opacity-40' : ''}`}
            />
          ))}

          <line x1={PAD.left} x2={W - PAD.right} y1={zeroY} y2={zeroY} className="stroke-ink-subtle" strokeWidth="1" />

          {runOutIndex >= 0 && (
            <text
              x={Math.min(Math.max(center(runOutIndex), 40), W - 40)}
              y={11}
              textAnchor="middle"
              className="fill-warn-600 text-[10px] font-semibold dark:fill-orange-300"
            >
              ▼ Hết tiền {shortDate(runOutDate!)}
            </text>
          )}

          {points.map((p, i) =>
            p.dueItems.length ? <circle key={p.date} cx={center(i)} cy={H - 20} r="2.5" className="fill-ink-muted" /> : null,
          )}

          {axisLabels.map((i) => (
            <text
              key={i}
              x={i === 0 ? PAD.left : i === lastIndex ? W - PAD.right : center(i)}
              y={H - 4}
              textAnchor={i === 0 ? 'start' : i === lastIndex ? 'end' : 'middle'}
              className={`text-[9px] ${i === runOutIndex ? 'fill-warn-600 font-semibold dark:fill-orange-300' : 'fill-ink-subtle'}`}
            >
              {axisText(i)}
            </text>
          ))}

          {/* Vùng chạm phủ cả cột lẫn khoảng trống, rộng hơn cột để dễ chạm trên điện thoại */}
          {points.map((p, i) => (
            <rect
              key={p.date}
              x={slotX(i)}
              y={0}
              width={slot}
              height={H}
              fill="transparent"
              tabIndex={0}
              role="button"
              aria-label={dayLabel(p, i)}
              className="cursor-pointer outline-none"
              onPointerEnter={() => setActive(i)}
              onClick={() => setActive(i)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
            />
          ))}
        </svg>
      </div>

      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 px-0.5 text-[10px] text-ink-muted">
        <Key className={POSITIVE} label="Còn tiền" />
        <Key className={NEGATIVE} label="Âm tiền" />
        <span className="flex items-center gap-1">
          <svg width="8" height="8" aria-hidden>
            <circle cx="4" cy="4" r="2.5" className="fill-ink-muted" />
          </svg>
          Ngày trả khoản cố định
        </span>
      </div>

      <figcaption className="mt-1.5 flex items-baseline justify-between gap-2 px-0.5">
        <span className={`text-[12px] font-semibold ${runOutDate ? 'text-warn-600 dark:text-orange-300' : 'text-ink'}`}>{summary}</span>
        <span className="shrink-0 text-[10px] text-ink-subtle">{sample ? 'Dữ liệu mẫu tới' : 'Tính tới'} {shortDate(asOf)}</span>
      </figcaption>

      <table className="sr-only">
        <caption>Số dư dự báo từng ngày</caption>
        <tbody>
          {points.map((p, i) => (
            <tr key={p.date}>
              <td>{dayLabel(p, i)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

function AllowanceNote({ allowance }: { allowance: SpendingAllowance }) {
  const { text, danger } = describeAllowance(allowance, formatVND);
  return (
    <p
      className={`mb-2 rounded-lg px-2 py-1.5 text-[12px] font-semibold ${
        danger ? 'bg-warn-50 text-warn-700 dark:bg-warn-500/15 dark:text-orange-300' : 'bg-brand-soft text-brand-fg'
      }`}
    >
      {text}
      {!danger && allowance.fixedBeforePayday > 0 && (
        <span className="block text-[11px] font-normal opacity-80">Đã trừ {formatVND(allowance.fixedBeforePayday)} khoản cố định tới lương</span>
      )}
      {danger && allowance.fixedBeforePayday > 0 && (
        <span className="block text-[11px] font-normal opacity-80">Khoản cố định tới lương: {formatVND(allowance.fixedBeforePayday)}</span>
      )}
    </p>
  );
}

function Headline({ label, value, danger }: { label: string; value: string; danger?: boolean }) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] text-ink-muted">{label}</p>
      <p className={`truncate text-[15px] font-bold ${danger ? 'text-warn-600 dark:text-orange-300' : 'text-ink'}`}>{value}</p>
    </div>
  );
}

function Key({ className, label }: { className: string; label: string }) {
  return (
    <span className="flex items-center gap-1">
      <svg width="8" height="8" aria-hidden>
        <rect width="8" height="8" rx="2" className={className} />
      </svg>
      {label}
    </span>
  );
}

function Tooltip({ point, isToday, leftPct }: { point: ForecastPoint; isToday: boolean; leftPct: number }) {
  return (
    <div
      className="pointer-events-none absolute top-0 z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-lg bg-card px-2.5 py-1.5 text-[11px] shadow-lg ring-1 ring-line"
      style={{ left: `${Math.min(Math.max(leftPct, 22), 78)}%` }}
    >
      <p className={`text-[13px] font-bold ${point.balance < 0 ? 'text-warn-600 dark:text-orange-300' : 'text-ink'}`}>{signedVND(point.balance)}</p>
      <p className="text-ink-muted">{isToday ? `Hôm nay ${shortDate(point.date)}` : `Cuối ngày ${shortDate(point.date)}`}</p>
      {point.dueItems.map((d) => (
        <p key={d.name} className="text-ink-muted">
          Trả {d.name} {formatVND(d.amount)}
        </p>
      ))}
    </div>
  );
}
