import { useCallback, useState } from 'react';

/**
 * #299: a saved guide offline whose photo was not stored (or a photo that fails online) falls back on purpose instead
 * of a broken image. Spread `imgProps` on the <img>; while `broken`, draw the fallback in its place. The ref catches a
 * photo that failed before React attached onError (an image already in the page when it hydrates).
 */
export function useBrokenImage(src: string | null | undefined) {
  const [failed, setFailed] = useState<string | null>(null);
  const ref = useCallback(
    (img: HTMLImageElement | null) => {
      if (img && src && img.complete && img.naturalWidth === 0 && img.currentSrc) setFailed(src);
    },
    [src],
  );
  const onError = useCallback(() => setFailed(src ?? null), [src]);
  return { broken: Boolean(src) && failed === src, imgProps: { ref, onError } };
}
