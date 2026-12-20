import { useCallback, useEffect, useRef, useState } from 'react';
import type { Page } from '../../api/community';
import { mergeById } from './logic';

export interface CursorList<X> {
  items: X[];
  nextCursor: string | null;
  loading: boolean;
  loadingMore: boolean;
  error: unknown;
  moreError: unknown;
  loadMore: () => void;
  reload: () => void;
  update: (change: (items: X[]) => X[]) => void;
}

/**
 * One paginated list (Community-Frontend 6.2). Changing `key` aborts the request in flight, so an older answer never
 * overwrites a newer one; "Show more" cannot send two requests for the same cursor.
 */
export function useCursorList<X extends { id: string }>(key: string, load: (after: string | null, signal: AbortSignal) => Promise<Page<X>>): CursorList<X> {
  const [items, setItems] = useState<X[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [moreError, setMoreError] = useState<unknown>(null);
  const [attempt, setAttempt] = useState(0);
  const generation = useRef(0);
  const busy = useRef(false);
  const loader = useRef(load);
  loader.current = load;

  useEffect(() => {
    const controller = new AbortController();
    const mine = ++generation.current;
    busy.current = false;
    setLoading(true);
    setError(null);
    setMoreError(null);
    loader.current(null, controller.signal)
      .then((page) => {
        if (generation.current !== mine) return;
        setItems(page.items);
        setNextCursor(page.next_cursor);
      })
      .catch((problem: unknown) => {
        if (generation.current === mine && !controller.signal.aborted) setError(problem);
      })
      .finally(() => {
        if (generation.current === mine) setLoading(false);
      });
    return () => controller.abort();
  }, [key, attempt]);

  const loadMore = useCallback(() => {
    if (busy.current || nextCursor === null) return;
    busy.current = true;
    const mine = generation.current;
    setLoadingMore(true);
    setMoreError(null);
    loader.current(nextCursor, new AbortController().signal)
      .then((page) => {
        if (generation.current !== mine) return;
        setItems((current) => mergeById(current, page.items));
        setNextCursor(page.next_cursor);
      })
      .catch((problem: unknown) => {
        if (generation.current === mine) setMoreError(problem);
      })
      .finally(() => {
        busy.current = false;
        if (generation.current === mine) setLoadingMore(false);
      });
  }, [nextCursor]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  const update = useCallback((change: (items: X[]) => X[]) => setItems((current) => change(current)), []);
  return { items, nextCursor, loading, loadingMore, error, moreError, loadMore, reload, update };
}
