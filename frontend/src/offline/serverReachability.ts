/**
 * Tracks whether the API server itself is currently reachable (Handoff F3).
 *
 * `navigator.onLine` only reflects local network interfaces, not whether the backend is down or
 * recovered while the browser stayed online. Every live API response or failure updates this state
 * so pack freshness checks can re-run as soon as the server answers again.
 */
export type ServerReachability = 'unknown' | 'reachable' | 'unreachable';

let state: ServerReachability = 'unknown';
const recoveryListeners = new Set<() => void>();

export function getServerReachability(): ServerReachability {
  return state;
}

export function reportServerUnreachable(): void {
  state = 'unreachable';
}

export function reportServerReachable(): void {
  const wasUnreachable = state === 'unreachable';
  state = 'reachable';
  if (wasUnreachable) {
    recoveryListeners.forEach((listener) => listener());
  }
}

export function onServerRecovered(listener: () => void): () => void {
  recoveryListeners.add(listener);
  return () => {
    recoveryListeners.delete(listener);
  };
}

export function resetServerReachability(): void {
  state = 'unknown';
  recoveryListeners.clear();
}
