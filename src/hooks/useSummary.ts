import { useEffect, useRef, useState } from 'react';
import { fetchSummary } from '../services/summaryService';
import type { AccountSummary, DataSource } from '../types';

/**
 * Số liệu thẻ tóm tắt; tải lại khi đổi tài khoản hoặc `version` tăng (cuộc trò chuyện mới, vừa thêm,
 * sửa, xoá lời nhắc). Tải lại cùng tài khoản thì giữ số cũ tới khi có số mới, để thẻ không nháy.
 * `onSource` báo nguồn dữ liệu (API hay dữ liệu mẫu) cho huy hiệu trên thanh trên cùng.
 */
export function useSummary(userId: string, version: number, onSource: (source: DataSource) => void) {
  const [summary, setSummary] = useState<AccountSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const shownUser = useRef<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    if (shownUser.current !== userId) setSummary(null);
    shownUser.current = userId;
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
