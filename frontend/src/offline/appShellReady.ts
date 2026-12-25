import { useSyncExternalStore } from 'react';

/*
 * Whether the app itself can reopen without internet (#303). A saved pack is only data: on a first visit the
 * service worker may still be downloading the app when the pack is saved, and a reload offline then finds
 * nothing. The service worker's install stores the whole app shell before it activates, so "ready" is an
 * active worker that has finished activating. Followed through the browser's own events; never a fixed delay.
 *
 * - installing: not registered yet, or still downloading the app (stay online);
 * - ready: a reload without internet opens the app;
 * - failed: the install stopped (a download failed); retryShellInstall() tries again;
 * - unsupported: this browser has no service workers (for example some private windows).
 */
export type ShellState = 'installing' | 'ready' | 'failed' | 'unsupported';

/** Where the build puts the worker (vite.config.ts: `filename: 'sw.ts'`); a retry uses the address registration gave. */
const DEFAULT_SW_URL = '/sw.js';

let state: ShellState = initialState();
let swUrl = DEFAULT_SW_URL;
let watched: ServiceWorkerRegistration | null = null;
const listeners = new Set<() => void>();

function initialState(): ShellState {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return 'unsupported';
  // `npm run dev` registers no worker (vite.config.ts), so development never waits for one.
  if (import.meta.env.DEV) return 'ready';
  return navigator.serviceWorker.controller ? 'ready' : 'installing';
}

function set(next: ShellState) {
  if (next === state) return;
  state = next;
  listeners.forEach((listener) => listener());
}

/** Reads the registration's workers again after any of them changes state. */
function evaluate(registration: ServiceWorkerRegistration) {
  if (registration !== watched) return; // a retry replaced it
  const active = registration.active;
  if (active) {
    if (active.state === 'activated') set('ready');
    else {
      set('installing');
      active.addEventListener('statechange', () => evaluate(registration), { once: true });
    }
    return;
  }
  const pending = registration.installing ?? registration.waiting;
  if (pending) {
    set('installing');
    pending.addEventListener('statechange', () => evaluate(registration), { once: true });
    return;
  }
  // No worker left and none active: the install was thrown away (a precache download failed).
  set(navigator.serviceWorker.controller ? 'ready' : 'failed');
}

/** UpdatePrompt passes the registration once the app has registered its worker. */
export function watchShellRegistration(registration: ServiceWorkerRegistration | undefined, url?: string): void {
  if (url) swUrl = url;
  if (!registration) {
    if (state !== 'ready') set('failed');
    return;
  }
  watched = registration;
  registration.addEventListener('updatefound', () => evaluate(registration));
  evaluate(registration);
}

/** Registration itself failed (UpdatePrompt's onRegisterError). Nothing changes if the app already reopens offline. */
export function markShellFailed(): void {
  if (state !== 'ready' && state !== 'unsupported') set('failed');
}

/** Try again: register the worker anew, which downloads the app shell again. */
export async function retryShellInstall(): Promise<void> {
  if (state !== 'failed') return;
  set('installing');
  try {
    watchShellRegistration(await navigator.serviceWorker.register(swUrl, { scope: '/' }));
  } catch {
    set('failed');
  }
}

export const shellStore = {
  subscribe(listener: () => void) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
  getSnapshot: () => state,
};

export function useAppShellReady(): ShellState {
  return useSyncExternalStore(shellStore.subscribe, shellStore.getSnapshot, shellStore.getSnapshot);
}

/** For tests only: start again as if the page had just loaded. */
export function resetShellReadyForTests(next: ShellState = initialState()): void {
  state = next;
  swUrl = DEFAULT_SW_URL;
  watched = null;
}
