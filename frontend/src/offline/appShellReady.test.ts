/** #303: "Ready" waits until the app itself reopens without internet, followed through the worker's own events. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { markShellFailed, resetShellReadyForTests, retryShellInstall, shellStore, watchShellRegistration } from './appShellReady';

class FakeWorker extends EventTarget {
  constructor(public state: ServiceWorkerState) { super(); }
  move(state: ServiceWorkerState) { this.state = state; this.dispatchEvent(new Event('statechange')); }
}

class FakeRegistration extends EventTarget {
  installing: FakeWorker | null = null;
  waiting: FakeWorker | null = null;
  active: FakeWorker | null = null;
}

const asRegistration = (r: FakeRegistration) => r as unknown as ServiceWorkerRegistration;
let serviceWorker: { controller: object | null; register: ReturnType<typeof vi.fn> };

beforeEach(() => {
  serviceWorker = { controller: null, register: vi.fn() };
  vi.stubGlobal('navigator', { serviceWorker });
  resetShellReadyForTests('installing');
});

afterEach(() => vi.unstubAllGlobals());

describe('appShellReady (#303)', () => {
  it('stays installing while the first worker downloads the app, and is ready only once it has activated', () => {
    const registration = new FakeRegistration();
    const worker = new FakeWorker('installing');
    registration.installing = worker;
    watchShellRegistration(asRegistration(registration), '/sw.js');
    expect(shellStore.getSnapshot()).toBe('installing');

    // Installed with nothing active: the browser moves it straight to activating.
    registration.installing = null;
    registration.active = worker;
    worker.move('installed');
    expect(shellStore.getSnapshot()).toBe('installing');
    worker.move('activating');
    expect(shellStore.getSnapshot()).toBe('installing');
    worker.move('activated');
    expect(shellStore.getSnapshot()).toBe('ready');
  });

  it('is failed when the install is thrown away, and Try again registers the worker anew', async () => {
    const registration = new FakeRegistration();
    const worker = new FakeWorker('installing');
    registration.installing = worker;
    watchShellRegistration(asRegistration(registration), '/sw.js');
    registration.installing = null;
    worker.move('redundant');
    expect(shellStore.getSnapshot()).toBe('failed');

    const again = new FakeRegistration();
    again.active = new FakeWorker('activated');
    serviceWorker.register.mockResolvedValue(again);
    await retryShellInstall();
    expect(serviceWorker.register).toHaveBeenCalledWith('/sw.js', { scope: '/' });
    expect(shellStore.getSnapshot()).toBe('ready');
  });

  it('counts an active worker as ready even if this page is not controlled (a hard reload)', () => {
    const registration = new FakeRegistration();
    registration.active = new FakeWorker('activated');
    watchShellRegistration(asRegistration(registration));
    expect(shellStore.getSnapshot()).toBe('ready');
  });

  it('a later update does not take Ready away', () => {
    const registration = new FakeRegistration();
    registration.active = new FakeWorker('activated');
    watchShellRegistration(asRegistration(registration));
    registration.installing = new FakeWorker('installing');
    registration.dispatchEvent(new Event('updatefound'));
    expect(shellStore.getSnapshot()).toBe('ready');
  });

  it('a registration error is failed only while the app cannot reopen offline', () => {
    markShellFailed();
    expect(shellStore.getSnapshot()).toBe('failed');
    resetShellReadyForTests('ready');
    markShellFailed();
    expect(shellStore.getSnapshot()).toBe('ready');
  });

  it('tells subscribers when it changes', () => {
    const heard = vi.fn();
    const stop = shellStore.subscribe(heard);
    const registration = new FakeRegistration();
    registration.active = new FakeWorker('activated');
    watchShellRegistration(asRegistration(registration));
    stop();
    expect(heard).toHaveBeenCalledTimes(1);
  });
});
