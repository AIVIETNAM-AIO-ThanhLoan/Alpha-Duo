import { useEffect, useState } from 'react';
import { fetchSummary } from '../services/summaryService';
import type { AccountSummary, DataSource } from '../types';

/**
 * Số liệu thẻ tóm tắt; tải lại khi đổi tài khoản hoặc `version` tăng (bắt đầu cuộc trò chuyện mới).
 * `onSource` báo nguồn dữ liệu (API hay dữ liệu mẫu) cho huy hiệu trên thanh trên cùng.
 */
export function useSummary(userId: string, version: number, onSource: (source: DataSource) => void) {
  const [summary, setSummary] = useState<AccountSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setSummary(null);
    setLoading(true);
    fetchSummary(userId)
      .then((r) => {
        if (cancelled) return;
        setSummary(r.summary);
        onSource(r.source);
      })
      .catch(() => undefined)
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [userId, version, onSource]);

  return { summary, loading };
}
