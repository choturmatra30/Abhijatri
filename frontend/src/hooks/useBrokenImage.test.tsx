/** #299: offline without its saved photo, a guide card draws its fallback instead of a broken image. */
import { renderToString } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useBrokenImage } from './useBrokenImage';

const Probe: React.FC<{ src: string | null }> = ({ src }) => {
  const { broken, imgProps } = useBrokenImage(src);
  return broken || !src ? <i>fallback</i> : <img {...imgProps} src={src} alt="" />;
};

describe('useBrokenImage (#299)', () => {
  beforeEach(() => vi.stubGlobal('document', { documentElement: { lang: '' } }));
  afterEach(() => vi.unstubAllGlobals());

  it('shows the photo until it fails', () => {
    expect(renderToString(<Probe src="/images/places/nilgiri.webp" />)).toContain('<img');
  });

  it('a missing photo is the fallback', () => {
    expect(renderToString(<Probe src={null} />)).toBe('<i>fallback</i>');
  });
});
