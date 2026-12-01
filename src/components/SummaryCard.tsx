import { useMemo, useState, type ReactNode } from 'react';
import { getSeedForecastInput, getSeedSpentToday } from '../data/seed';
import type { AccountSummary, DemoAccount } from '../types';
import {
  describeAllowance,
  describeForecast,
  describeToday,
  projectBalance,
  spendingAllowance,
  todayAllowance,
  type BalanceForecast,
  type SpendingAllowance,
  type TodayAllowance,
} from '../utils/forecast';
import { APP_CONFIG } from '../config';
import { formatVND } from '../utils/format';
import ForecastSheet from './ForecastSheet';
import { AlertIcon, ChevronDownIcon, EyeIcon, EyeOffIcon, WalletIcon } from './icons';

const COLLAPSED_KEY = `${APP_CONFIG.storageKeyPrefix}:summaryCollapsed`;

/** Mặc định thu gọn để thẻ không che hội thoại; nhớ lựa chọn trên máy này (không có storage vẫn chạy). */
function loadCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSED_KEY) !== '0';
  } catch {
    return true;
  }
}

function saveCollapsed(collapsed: boolean) {
  try {
    localStorage.setItem(COLLAPSED_KEY, collapsed ? '1' : '0');
  } catch {
    // Trình duyệt chặn storage thì chỉ không nhớ, không sao.
  }
}

interface Props {
  persona: DemoAccount;
  summary: AccountSummary | null;
  loading: boolean;
  /** Số liệu từ backend thật: biểu đồ lấy dãy số dư của API, không dùng dữ liệu mẫu */
  fromApi: boolean;
}

interface ChartData {
  forecast: BalanceForecast;
  allowance: SpendingAllowance;
  /** null khi backend cũ chưa trả số đã tiêu hôm nay */
  today: TodayAllowance | null;
  asOf: string;
  sample: boolean;
}

/** Backend có dãy số dư thì dùng (tự cập nhật khi thêm, sửa, xoá lời nhắc); chạy không có backend thì tính từ dữ liệu mẫu. */
function chartData(userId: string, summary: AccountSummary | null, fromApi: boolean): ChartData | null {
  if (fromApi) {
    if (!summary?.points?.length) return null;
    const { points, brokeDate, shortfallAtPayday, asOf, fixedBeforePayday, safeDailySpend, shortEvenIfNoSpending, spentToday, leftToday, overspentToday } =
      summary;
    const forecast = { points, runOutDate: brokeDate ?? null, shortfallAtPayday: shortfallAtPayday ?? points[points.length - 1].balance };
    // Backend cũ chưa trả mức tiêu mỗi ngày thì tính từ dãy số dư, cùng công thức
    const allowance =
      safeDailySpend !== undefined && fixedBeforePayday !== undefined && shortEvenIfNoSpending !== undefined
        ? { fixedBeforePayday, safeDailySpend, shortEvenIfNoSpending }
        : spendingAllowance(forecast);
    const today =
      spentToday !== undefined && leftToday !== undefined && overspentToday !== undefined ? { spentToday, leftToday, overspentToday } : null;
    return { forecast, allowance, today, asOf: (asOf ?? points[0].date).slice(0, 10), sample: false };
  }
  const seed = getSeedForecastInput(userId);
  if (!seed) return null;
  const forecast = projectBalance(seed);
  const allowance = spendingAllowance(forecast);
  const today = todayAllowance(allowance.safeDailySpend, getSeedSpentToday(userId));
  return { forecast, allowance, today, asOf: seed.asOf, sample: true };
}

export default function SummaryCard({ persona, summary, loading, fromApi }: Props) {
  const [hidden, setHidden] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(loadCollapsed);
  const chart = useMemo(() => chartData(persona.userId, summary, fromApi), [persona.userId, summary, fromApi]);
  const { profile } = persona;
  const money = (n: number | undefined) => (n === undefined ? (loading ? '…' : '—') : hidden ? '••••••' : formatVND(n));
  const days = summary?.daysToPayday;

  const toggleCollapsed = () =>
    setCollapsed((c) => {
      saveCollapsed(!c);
      return !c;
    });
  // "Ngày nhận lương hưu" -> "Nhận lương hưu" cho dòng thu gọn
  const paydayShort = persona.paydayLabel.replace(/^Ngày n/, 'N');
  const daysText = days === undefined ? (loading ? '…' : '—') : days === 0 ? 'Hôm nay 🎉' : `Còn ${days} ngày`;
  const eyeButton = (
    <button
      type="button"
      onClick={() => setHidden((h) => !h)}
      className="-m-1 rounded-full p-1 text-ink-subtle hover:text-brand-accent"
      aria-label={hidden ? 'Hiện số tiền' : 'Ẩn số tiền'}
    >
      {hidden ? <EyeOffIcon width={13} height={13} /> : <EyeIcon width={13} height={13} />}
    </button>
  );
  const toggleButton = (
    <button
      type="button"
      onClick={toggleCollapsed}
      className="-mr-1 shrink-0 rounded-full p-1 text-ink-subtle hover:bg-brand-soft hover:text-brand-accent"
      aria-expanded={!collapsed}
      aria-label={collapsed ? 'Mở thẻ tóm tắt' : 'Thu gọn thẻ tóm tắt'}
    >
      <ChevronDownIcon width={16} height={16} className={`transition-transform ${collapsed ? '' : 'rotate-180'}`} />
    </button>
  );

  return (
    <div className="bg-gradient-to-r from-brand-700 via-brand-600 to-brand-500 dark:from-brand-900 dark:via-brand-800 dark:to-brand-700 px-3 pb-2">
      {collapsed ? (
        <div className="rounded-2xl bg-card px-3 py-2 shadow-sm">
          <div className="flex items-center gap-2 text-[12px]">
            <span className="shrink-0 text-ink-muted">Số dư</span>
            <span className="min-w-0 truncate font-bold text-brand-accent">{money(summary?.balance)}</span>
            {eyeButton}
            <span className="min-w-0 flex-1 truncate text-right text-ink-subtle">
              {days === undefined ? '' : `${paydayShort}: ${days === 0 ? 'hôm nay 🎉' : `còn ${days} ngày`}`}
            </span>
            {toggleButton}
          </div>
          {chart && <CompactStatus chart={chart} money={money} onOpen={() => setSheetOpen(true)} />}
        </div>
      ) : (
        <div className="rounded-2xl bg-card p-3 shadow-sm">
          <div className="flex items-start gap-1">
            <div className="grid min-w-0 flex-1 grid-cols-3 gap-2">
              <Stat label="Số dư" value={money(summary?.balance)} highlight action={eyeButton} />
              <Stat label="Đã chi tháng này" value={money(summary?.spentThisMonth)} />
              <Stat label={persona.paydayLabel} value={`Ngày ${summary?.payday ?? profile.payday}`} sub={daysText} />
            </div>
            {toggleButton}
          </div>
          {chart && <ForecastLine forecast={chart.forecast} onOpen={() => setSheetOpen(true)} />}
          {chart && <AllowanceLine allowance={chart.allowance} today={chart.today} money={money} />}
        </div>
      )}
      {chart && (
        <ForecastSheet
          open={sheetOpen}
          forecast={chart.forecast}
          allowance={chart.allowance}
          asOf={chart.asOf}
          sample={chart.sample}
          onClose={() => setSheetOpen(false)}
        />
      )}
    </div>
  );
}

/**
 * Dòng thứ hai khi thu gọn: ưu tiên cảnh báo hết tiền trước lương, không thì "Hôm nay còn được tiêu …".
 * Bấm để mở biểu đồ dự báo như nút "Xem".
 */
function CompactStatus({ chart, money, onOpen }: { chart: ChartData; money: (n: number) => string; onOpen: () => void }) {
  const forecast = describeForecast(chart.forecast);
  const allowance = chart.today ? describeToday(chart.today, money) : describeAllowance(chart.allowance, money);
  const { text, danger } = forecast.danger ? { text: forecast.short, danger: true } : allowance;
  const Icon = forecast.danger ? AlertIcon : WalletIcon;
  return (
    <button
      type="button"
      onClick={onOpen}
      className={`mt-1 flex w-full items-center gap-1.5 text-left text-[12px] font-semibold ${
        danger ? 'text-warn-700 dark:text-orange-300' : 'text-brand-fg'
      }`}
      aria-label={`${text}. Xem biểu đồ dự báo`}
    >
      <Icon width={14} height={14} className="shrink-0" />
      <span className="min-w-0 flex-1 truncate">{text}</span>
      <span className="shrink-0 text-[11px] font-semibold text-ink-muted">Xem ›</span>
    </button>
  );
}

interface StatProps {
  label: string;
  value: string;
  sub?: string;
  highlight?: boolean;
  /** Nút nhỏ cạnh nhãn, ví dụ ẩn/hiện số tiền */
  action?: ReactNode;
}

function Stat({ label, value, sub, highlight, action }: StatProps) {
  return (
    <div className={`min-w-0 rounded-xl px-2 py-1.5 ${highlight ? 'bg-brand-soft' : 'bg-surface'}`}>
      <p className="flex items-center justify-between gap-1 text-[11px] leading-tight text-ink-muted">
        {label}
        {action}
      </p>
      <p className={`truncate text-[13px] font-bold ${highlight ? 'text-brand-accent' : 'text-ink'}`}>{value}</p>
      {sub && <p className="truncate text-[11px] text-ink-subtle">{sub}</p>}
    </div>
  );
}

/**
 * "Hôm nay còn được tiêu …", hoặc số tiền đã tiêu vượt; backend cũ chưa có số hôm nay thì hiện mức tiêu mỗi ngày.
 * Số do code tính, ẩn theo nút con mắt.
 */
function AllowanceLine({
  allowance,
  today,
  money,
}: {
  allowance: SpendingAllowance;
  today: TodayAllowance | null;
  money: (n: number) => string;
}) {
  const { text, danger } = today ? describeToday(today, money) : describeAllowance(allowance, money);
  return (
    <p
      className={`mt-1.5 flex items-center gap-1.5 px-2.5 text-[12px] font-semibold ${
        danger ? 'text-warn-700 dark:text-orange-300' : 'text-brand-fg'
      }`}
    >
      <WalletIcon width={14} height={14} className="shrink-0" />
      <span className="min-w-0 flex-1 truncate">{text}</span>
    </p>
  );
}

function ForecastLine({ forecast, onOpen }: { forecast: BalanceForecast; onOpen: () => void }) {
  const { short, danger } = describeForecast(forecast);
  return (
    <button
      type="button"
      onClick={onOpen}
      className={`mt-2 flex w-full items-center gap-1.5 rounded-xl px-2.5 py-1.5 text-left text-[12px] font-medium transition active:scale-[0.99] ${
        danger
          ? 'bg-warn-50 text-warn-700 hover:bg-warn-100 dark:bg-warn-500/15 dark:text-orange-300'
          : 'bg-surface text-ink-muted hover:bg-brand-soft'
      }`}
      aria-label={`${short}. Xem biểu đồ dự báo`}
    >
      {danger && <AlertIcon width={14} height={14} className="shrink-0" />}
      <span className="min-w-0 flex-1 truncate">{short}</span>
      <span className="shrink-0 font-semibold">Xem ›</span>
    </button>
  );
}
