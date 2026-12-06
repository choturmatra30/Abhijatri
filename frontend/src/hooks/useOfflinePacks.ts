import { useEffect, useSyncExternalStore } from 'react';
import { checkFreshness, packsStore, refreshPacks } from '../offline/packManager';
import { getServerReachability, onServerRecovered } from '../offline/serverReachability';
import { useOnlineStatus } from './useNetworkState';

/** The device's packs and download jobs (R13), shared by every component that shows them. */
export function useOfflinePacks() {
  const snapshot = useSyncExternalStore(packsStore.subscribe, packsStore.getSnapshot);
  useEffect(() => {
    if (snapshot.packs === null) void refreshPacks();
  }, [snapshot.packs]);
  return snapshot;
}

const RECONNECT_DEBOUNCE_MS = 2_000;

/**
 * Mounted once at the app root (Offline-Frontend-Guideline 5.3; Handoff F3): checks stored packs
 * against the server on start while online, when the browser reconnects, when the API recovers
 * after an outage while the browser stayed online, and when returning to an idle tab after an
 * outage. Debounced, so bursts run once; does nothing when no pack is stored.
 */
export function useReconnectPackCheck(): void {
  const online = useOnlineStatus();
  useEffect(() => {
    if (!online) return undefined;
    let timer: number | undefined;
    const schedule = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => void checkFreshness(), RECONNECT_DEBOUNCE_MS);
    };

    schedule();
    const unsubRecovery = onServerRecovered(() => {
      if (!packsStore.getSnapshot().checking) schedule();
    });
    const onVisible = () => {
      if (typeof document !== 'undefined' && document.visibilityState === 'visible' && getServerReachability() === 'unreachable') {
        schedule();
      }
    };
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', onVisible);
    }

    return () => {
      window.clearTimeout(timer);
      unsubRecovery();
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', onVisible);
      }
    };
  }, [online]);
}
