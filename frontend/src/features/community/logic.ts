/**
 * Pure rules of the Community screens (Community-Frontend 4.1): freshness wording, list updates, share links and the
 * in-memory cache. No React here, so all of it is tested in Node.
 */

import type { Freshness, Page, Post, Reply } from '../../api/community';
import { formatNumber } from '../../utils/format';

type T = (bn: string, en: string) => string;
type Language = 'bn' | 'en';

/* ---------- freshness: from the server's numbers only, never from the device clock (CM 5) ---------- */

export function ageWords(t: T, language: Language, freshness: Freshness): string {
  const days = freshness.age_days;
  if (days <= 0) return t('আজ', 'today');
  if (days === 1) return t('১ দিন আগে', '1 day ago');
  return t(`${formatNumber(days, language)} দিন আগে`, `${days} days ago`);
}

export const isStale = (freshness: Freshness | null): boolean => Boolean(freshness?.stale);

/* ---------- list updates ---------- */

interface Identified { id: string }

/** Appends a page, dropping items already shown (a page boundary can shift while reading). */
export function mergeById<X extends Identified>(current: readonly X[], incoming: readonly X[]): X[] {
  const seen = new Set(current.map((item) => item.id));
  return [...current, ...incoming.filter((item) => !seen.has(item.id))];
}

/** Replaces one item in place, keeping the order. */
export const replaceById = <X extends Identified>(items: readonly X[], next: X): X[] => items.map((item) => (item.id === next.id ? next : item));

export const removeById = <X extends Identified>(items: readonly X[], itemId: string): X[] => items.filter((item) => item.id !== itemId);

/** After a block, the other person's posts and replies leave every loaded list (CF 3.14). */
export const removeAuthor = <X extends Post | Reply>(items: readonly X[], userId: string): X[] => items.filter((item) => item.author.user_id !== userId);

/** Accepting an answer moves the label at once (the one optimistic update, CF 10.4). */
export const markAccepted = (replies: readonly Reply[], replyId: string | null): Reply[] =>
  replies.map((reply) => (reply.is_accepted === (reply.id === replyId) ? reply : { ...reply, is_accepted: reply.id === replyId }));

/* ---------- share links: the token lives in the fragment, never in a path or query (CF 3.8) ---------- */

const SLUG = /^[a-z0-9][a-z0-9-]{1,59}$/;
const TOKEN = /^[A-Za-z0-9_-]{20,200}$/;

export function buildShareLink(origin: string, slug: string, token: string): string {
  return `${origin}/communities/join#${slug}.${token}`;
}

export function parseShareFragment(fragment: string): { slug: string; token: string } | null {
  const text = fragment.replace(/^#/, '');
  const dot = text.indexOf('.');
  if (dot < 1) return null;
  const slug = text.slice(0, dot);
  const token = text.slice(dot + 1);
  return SLUG.test(slug) && TOKEN.test(token) ? { slug, token } : null;
}

/* ---------- in-memory cache, per signed-in person; never on disk (CF 6.3, CM 7) ---------- */

const LIMIT = 50;
let owner: string | null = null;
const entries = new Map<string, { at: number; value: unknown }>();

export function cacheGet<V>(userId: string, key: string, maxAgeMs: number, now: number = Date.now()): V | undefined {
  if (owner !== userId) return undefined;
  const found = entries.get(key);
  if (!found || now - found.at > maxAgeMs) return undefined;
  return found.value as V;
}

export function cachePut(userId: string, key: string, value: unknown, now: number = Date.now()): void {
  if (owner !== userId) {
    entries.clear();
    owner = userId;
  }
  entries.delete(key);
  entries.set(key, { at: now, value });
  while (entries.size > LIMIT) entries.delete(entries.keys().next().value as string);
}

export function cacheDrop(prefix: string): void {
  for (const key of [...entries.keys()]) if (key.startsWith(prefix)) entries.delete(key);
}

/** Called on sign-out and when the session ends (SessionContext). */
export function clearCommunityCache(): void {
  entries.clear();
  owner = null;
}

export const cacheSize = (): number => entries.size;

/* ---------- pages ---------- */

export const emptyPage = <X>(): Page<X> => ({ items: [], next_cursor: null });
