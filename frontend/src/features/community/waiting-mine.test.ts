/** #211: the feed tells an author how many of their posts here still wait for review. */
import { describe, expect, it } from 'vitest';
import type { Post } from '../../api/community';
import { waitingMine } from './logic';

const post = (status: Post['status']) => ({ id: Math.random().toString(), status }) as unknown as Post;

describe('waitingMine', () => {
  it('counts only posts still waiting', () => {
    expect(waitingMine({ items: [post('PENDING'), post('PUBLISHED'), post('PENDING'), post('REJECTED')], next_cursor: null })).toEqual({ count: 2, more: false });
  });
  it('says "more" when a full page is all waiting and there is another page', () => {
    expect(waitingMine({ items: [post('PENDING'), post('PENDING')], next_cursor: 'c' })).toEqual({ count: 2, more: true });
    expect(waitingMine({ items: [post('PENDING'), post('PUBLISHED')], next_cursor: 'c' })).toEqual({ count: 1, more: false });
  });
  it('is zero with nothing waiting', () => {
    expect(waitingMine({ items: [], next_cursor: null }).count).toBe(0);
  });
});
