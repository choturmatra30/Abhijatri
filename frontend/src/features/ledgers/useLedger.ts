/**
 * One ledger on screen: the server's summary when it answers, else the device copy with its age (15.1).
 * Queued writes are sent on `online`, on focus, after each load and on "Sync now" (15.3), then the copy
 * is brought up to date from the change feed.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from '../../api/client';
import { getLedger, type LedgerSummary } from '../../api/ledgers';
import { useSession } from '../../context/SessionContext';
import { flushLedger, keepLedger, listOps, provisionalView, pullLedger, readLedger, type FlushResult, type LedgerOutboxRecord, type ProvisionalView, type StoredLedger } from './offlineStore';

export interface LedgerState {
  summary: LedgerSummary | null;
  copy: StoredLedger | null;
  ops: LedgerOutboxRecord[];
  provisional: ProvisionalView | null;
  /** True while showing the device copy because the server did not answer. */
  fromCopy: boolean;
  loading: boolean;
  error: unknown;
  /** Access ended: the server answered 404 (CST-X10). */
  gone: boolean;
  lastFlush: FlushResult | null;
  reload: () => Promise<void>;
  syncNow: () => Promise<void>;
}

export function useLedger(ledgerId: string | null): LedgerState {
  const { session } = useSession();
  const userId = session.kind === 'member' ? session.userId : null;
  const [summary, setSummary] = useState<LedgerSummary | null>(null);
  const [copy, setCopy] = useState<StoredLedger | null>(null);
  const [ops, setOps] = useState<LedgerOutboxRecord[]>([]);
  const [fromCopy, setFromCopy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [gone, setGone] = useState(false);
  const [lastFlush, setLastFlush] = useState<FlushResult | null>(null);
  const busy = useRef(false);

  const refreshLocal = useCallback(async () => {
    if (!userId || !ledgerId) return;
    setCopy(await readLedger(userId, ledgerId));
    setOps(await listOps(userId, ledgerId));
  }, [userId, ledgerId]);

  const syncNow = useCallback(async () => {
    if (!userId || !ledgerId || busy.current) return;
    busy.current = true;
    try {
      const result = await flushLedger(userId, ledgerId);
      setLastFlush(result);
      if (result.accessEnded) {
        setGone(true);
        return;
      }
      if (result.waiting === 0) {
        const fresh = await pullLedger(userId, ledgerId);
        if (fresh === null) setGone(true);
        else {
          setSummary(fresh);
          setFromCopy(false);
        }
      }
    } catch {
      // Still offline: the copy stays on screen; nothing local is deleted (Offline guideline 2.10).
    } finally {
      busy.current = false;
      await refreshLocal();
    }
  }, [userId, ledgerId, refreshLocal]);

  const reload = useCallback(async () => {
    if (!ledgerId) return;
    setLoading(true);
    setError(null);
    if (userId) {
      const local = await readLedger(userId, ledgerId);
      if (local) {
        setCopy(local);
        setSummary((current) => current ?? (local.summary as unknown as LedgerSummary));
      }
    }
    try {
      const fresh = await getLedger(ledgerId);
      setSummary(fresh);
      setFromCopy(false);
      if (userId) await keepLedger(userId, fresh);
      void syncNow();
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 404) setGone(true);
      setError(reason);
      setFromCopy(true);
    } finally {
      setLoading(false);
      await refreshLocal();
    }
  }, [ledgerId, userId, syncNow, refreshLocal]);

  useEffect(() => { void reload(); }, [reload]);

  useEffect(() => {
    const go = () => { void syncNow(); };
    const visible = () => { if (document.visibilityState === 'visible') go(); };
    window.addEventListener('online', go);
    document.addEventListener('visibilitychange', visible);
    return () => {
      window.removeEventListener('online', go);
      document.removeEventListener('visibilitychange', visible);
    };
  }, [syncNow]);

  const provisional = copy && ops.length ? safeProvisional(copy, ops) : null;
  return { summary, copy, ops, provisional, fromCopy, loading, error, gone, lastFlush, reload, syncNow };
}

function safeProvisional(copy: StoredLedger, ops: LedgerOutboxRecord[]): ProvisionalView | null {
  try {
    return provisionalView(copy, ops);
  } catch {
    return null;
  }
}
