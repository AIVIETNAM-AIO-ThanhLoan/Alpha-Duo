import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, newRequestId } from '../services/apiClient';
import {
  checkinChallenge,
  fetchChallenge,
  startChallenge,
  stopChallenge,
  type Checkin,
  type NewChallenge,
} from '../services/challengeService';
import type { Challenge } from '../types';

const NETWORK_ERROR = 'Chưa kết nối được máy chủ, bạn thử lại nhé.';

const messageOf = (err: unknown) => (err instanceof ApiError ? err.message : NETWORK_ERROR);

/**
 * Thử thách giữ chuỗi của một tài khoản. Mỗi thao tác giữ `requestId` tới khi thành công,
 * nên bấm lại sau lỗi mạng không tạo hay ghi nhận trùng.
 */
export function useChallenge(userId: string) {
  const [challenge, setChallenge] = useState<Challenge | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  /** Câu chúc sau lần ghi nhận gần nhất (từ API, không gọi AI) */
  const [cheer, setCheer] = useState<string | null>(null);
  const pending = useRef(new Map<string, string>());

  const reload = useCallback(() => {
    let cancelled = false;
    fetchChallenge(userId)
      .then((c) => !cancelled && setChallenge(c))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [userId]);

  useEffect(() => {
    setChallenge(null);
    setCheer(null);
    setError(null);
    pending.current.clear();
    return reload();
  }, [reload]);

  /** Chạy một thao tác ghi với requestId cố định theo `key` cho tới khi thành công. */
  const write = useCallback(async <T>(key: string, run: (requestId: string) => Promise<T>): Promise<T> => {
    const requestId = pending.current.get(key) ?? newRequestId();
    pending.current.set(key, requestId);
    setBusy(true);
    setError(null);
    try {
      const result = await run(requestId);
      pending.current.delete(key);
      return result;
    } catch (err) {
      setError(messageOf(err));
      throw err;
    } finally {
      setBusy(false);
    }
  }, []);

  const start = useCallback(
    async (input: NewChallenge, requestId: string) => {
      const created = await startChallenge(userId, input, requestId);
      setChallenge(created);
      setCheer(null);
    },
    [userId],
  );

  const checkin = useCallback(
    async (input: Checkin) => {
      const key = `checkin:${input.day ?? 'today'}:${input.result}:${input.rescue ? 1 : 0}`;
      const updated = await write(key, (rid) => checkinChallenge(userId, input, rid));
      setChallenge(updated);
      setCheer(updated.message ?? null);
    },
    [userId, write],
  );

  const stop = useCallback(async () => {
    await write('stop', (rid) => stopChallenge(userId, rid));
    setChallenge(null);
    setCheer(null);
  }, [userId, write]);

  return {
    /** null: chưa có thử thách (hoặc đang tải) */
    challenge,
    busy,
    error,
    cheer,
    start,
    checkin,
    stop,
    clearError: useCallback(() => setError(null), []),
  };
}
