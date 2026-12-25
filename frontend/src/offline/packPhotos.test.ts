/** #299: a pack's photos are tracked apart from its text, so its row says Ready only once they are stored. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { StoredPack } from './db';

vi.mock('./packs', () => ({ downloadPack: vi.fn() }));
vi.mock('./packStore', () => ({ listStoredPacks: vi.fn(), deletePack: vi.fn(), markChecked: vi.fn() }));
vi.mock('./offlineImages', () => ({
  offlineImageUrls: vi.fn(() => ['/images/a.webp', '/images/b.webp', '/images/c.webp']),
  missingImages: vi.fn(),
  saveImagesForOffline: vi.fn(),
  forgetImages: vi.fn(),
}));

const ID = 'e43b9b11-c310-536b-afec-72e9586387eb';
const stored = {
  destination_id: ID,
  pack: { destination: { name_en: 'Sylhet', name_bn: 'সিলেট' }, guide_items: [], places: [] },
} as unknown as StoredPack;

async function setup() {
  vi.resetModules();
  const packs = vi.mocked(await import('./packs'));
  const store = vi.mocked(await import('./packStore'));
  const images = vi.mocked(await import('./offlineImages'));
  const manager = await import('./packManager');
  store.listStoredPacks.mockResolvedValue({ ok: true, value: { readable: [stored], outdated: [] } });
  packs.downloadPack.mockResolvedValue({ ok: true, value: stored } as never);
  return { images, manager };
}

describe('pack photos (#299)', () => {
  beforeEach(() => vi.clearAllMocks());
  afterEach(() => vi.restoreAllMocks());

  it('after the text is stored, the pack is "saving photos" until they are stored, then has no photo entry (Ready)', async () => {
    const { images, manager } = await setup();
    let finish: (n: number) => void = () => undefined;
    images.saveImagesForOffline.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    images.missingImages.mockResolvedValueOnce(['/images/a.webp', '/images/b.webp', '/images/c.webp']).mockResolvedValue([]);

    const done = manager.download(ID);
    await vi.waitFor(() => expect(images.saveImagesForOffline).toHaveBeenCalled());
    const during = manager.packsStore.getSnapshot();
    expect(during.packs).toHaveLength(1); // the guide text is readable offline already
    expect(during.jobs[ID]).toBeUndefined();
    expect(during.photos[ID]).toEqual({ status: 'saving' });

    finish(3);
    expect(await done).toBe(true);
    expect(manager.packsStore.getSnapshot().photos[ID]).toBeUndefined();
  });

  it('photos that could not be saved are counted, and Save photos fetches them again', async () => {
    const { images, manager } = await setup();
    images.saveImagesForOffline.mockResolvedValue(1);
    images.missingImages.mockResolvedValue(['/images/b.webp', '/images/c.webp']);
    await manager.download(ID);
    expect(manager.packsStore.getSnapshot().photos[ID]).toEqual({ status: 'missing', missing: 2, total: 3 });

    images.missingImages.mockResolvedValue([]);
    await manager.savePhotos(ID);
    expect(images.saveImagesForOffline).toHaveBeenCalledTimes(2);
    expect(manager.packsStore.getSnapshot().photos[ID]).toBeUndefined();
  });

  it('reads missing photos from the cache on a fresh start, in the same update as the packs', async () => {
    const { images, manager } = await setup();
    images.missingImages.mockResolvedValue(['/images/a.webp']);
    const seen: unknown[] = [];
    manager.packsStore.subscribe(() => seen.push(manager.packsStore.getSnapshot().photos[ID]));
    await manager.refreshPacks();
    expect(seen).toEqual([{ status: 'missing', missing: 1, total: 3 }]); // never a moment with packs but no photo state
  });
});
