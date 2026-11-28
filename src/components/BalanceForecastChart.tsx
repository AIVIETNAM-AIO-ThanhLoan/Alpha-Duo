import { useId } from 'react';
import { describeForecast, shortDate, type BalanceForecast } from '../utils/forecast';
import { formatVND } from '../utils/format';

interface Props {
  forecast: BalanceForecast;
  /** Ngày dữ liệu được tính (YYYY-MM-DD) */
  asOf: string;
}

const W = 320;
const H = 120;
const PAD = { left: 4, right: 4, top: 18, bottom: 16 };


/** Số dư dự báo từng ngày tới ngày lương; phần dưới 0 tô màu cảnh báo, đánh dấu ngày hết tiền. */
export default function BalanceForecastChart({ forecast, asOf }: Props) {
  const id = useId();
  const { points, runOutDate } = forecast;
  const payday = points[points.length - 1].date;
  const values = points.map((p) => p.balance);
  const yMax = Math.max(...values, 1) * 1.1;
  const yMin = Math.min(...values, 0) * 1.15;
  const x = (i: number) => PAD.left + (i * (W - PAD.left - PAD.right)) / Math.max(points.length - 1, 1);
  const y = (v: number) => PAD.top + ((yMax - v) / (yMax - yMin)) * (H - PAD.top - PAD.bottom);
  const zeroY = y(0);

  const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.balance).toFixed(1)}`).join(' ');
  const area = `${line} L${x(points.length - 1).toFixed(1)},${zeroY.toFixed(1)} L${x(0).toFixed(1)},${zeroY.toFixed(1)} Z`;
  const runOutIndex = runOutDate ? points.findIndex((p) => p.date === runOutDate) : -1;
  const runOutX = runOutIndex >= 0 ? x(runOutIndex) : 0;

  const summary = describeForecast(forecast).text;

  return (
    <figure className="rounded-xl bg-surface px-2 pb-1.5 pt-2">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label={summary}>
        <defs>
          <clipPath id={`${id}-above`}>
            <rect x="0" y="0" width={W} height={zeroY} />
          </clipPath>
          <clipPath id={`${id}-below`}>
            <rect x="0" y={zeroY} width={W} height={H - zeroY} />
          </clipPath>
        </defs>

        <path d={area} className="fill-brand-accent opacity-15" clipPath={`url(#${id}-above)`} />
        <path d={area} className="fill-warn-500 opacity-25" clipPath={`url(#${id}-below)`} />
        {yMin < 0 && (
          <line x1={PAD.left} x2={W - PAD.right} y1={zeroY} y2={zeroY} className="stroke-ink-subtle" strokeDasharray="3 3" />
        )}
        <path d={line} fill="none" strokeWidth="2" strokeLinejoin="round" className="stroke-brand-accent" clipPath={`url(#${id}-above)`} />
        <path d={line} fill="none" strokeWidth="2" strokeLinejoin="round" className="stroke-warn-600" clipPath={`url(#${id}-below)`} />

        {points.map((p, i) =>
          p.dueItems.length ? (
            <circle key={p.date} cx={x(i)} cy={y(p.balance)} r="2.5" className="fill-card stroke-brand-accent" strokeWidth="1.5">
              <title>{`${shortDate(p.date)}: ${p.dueItems.map((d) => `${d.name} ${formatVND(d.amount)}`).join(', ')}`}</title>
            </circle>
          ) : null,
        )}

        <line x1={x(points.length - 1)} x2={x(points.length - 1)} y1={PAD.top - 4} y2={H - PAD.bottom} className="stroke-ink-subtle" strokeDasharray="2 3" />

        {runOutIndex >= 0 && (
          <g>
            <line x1={runOutX} x2={runOutX} y1={PAD.top - 4} y2={zeroY} className="stroke-warn-600" strokeDasharray="2 2" />
            <circle cx={runOutX} cy={y(points[runOutIndex].balance)} r="3.5" className="fill-warn-600 stroke-card" strokeWidth="1.5" />
            <text
              x={runOutX + (runOutX > W * 0.6 ? -4 : 4)}
              y={10}
              textAnchor={runOutX > W * 0.6 ? 'end' : 'start'}
              className="fill-warn-600 text-[10px] font-semibold"
            >
              Hết tiền {shortDate(runOutDate!)}
            </text>
          </g>
        )}

        <text x={PAD.left} y={H - 3} className="fill-ink-subtle text-[9px]">
          {shortDate(points[0].date)}
        </text>
        <text x={W - PAD.right} y={H - 3} textAnchor="end" className="fill-ink-muted text-[9px] font-medium">
          Lương {shortDate(payday)}
        </text>
      </svg>
      <figcaption className="mt-1 flex items-baseline justify-between gap-2 px-0.5">
        <span className={`text-[12px] font-semibold ${runOutDate ? 'text-warn-600 dark:text-orange-300' : 'text-ink'}`}>{summary}</span>
        <span className="shrink-0 text-[10px] text-ink-subtle">Dữ liệu mẫu tới {shortDate(asOf)}</span>
      </figcaption>
    </figure>
  );
}
