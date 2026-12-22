/** A tour's tabs have their own address, /tours/:id/:tab, so reload, Back and a shared link keep the tab (#159). */

/** The address of one tab; Overview is the tour's own address. A private code (`?code=`) is kept. */
export function tourTabPath(publicId: string, tab: string, search = ''): string {
  const base = `/tours/${encodeURIComponent(publicId)}`;
  return `${tab === 'overview' ? base : `${base}/${encodeURIComponent(tab)}`}${search}`;
}

/** The tab an address asks for, or Overview when this tour does not have it (a module switched off, a typo). */
export function openTab(routeTab: string | undefined, available: readonly string[]): string {
  return routeTab && available.includes(routeTab) ? routeTab : 'overview';
}
