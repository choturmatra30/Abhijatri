/** Sharing real trip costs (#267; Docs/api/API.md 5.25): the group's answer on a ledger, and the quick cost form. */

import { call } from './auth';

export interface ShareState {
  pending: boolean; outcome: 'SHARED' | 'DECLINED' | null; offered: boolean; agreed: number; needed: number; you_agreed: boolean;
  blocked: 'PLACEHOLDERS' | 'NO_EXPENSES' | null;
  destinations: { id: string; name_bn: string; name_en: string }[]; place_ids: string[];
}
const path = (ledgerId: string) => `/api/v1/ledgers/${encodeURIComponent(ledgerId)}/feedback`;

export const getShareState = (ledgerId: string) => call<ShareState>(path(ledgerId), { method: 'GET' });
export const answerShare = (ledgerId: string, body: { action: 'OFFER' | 'AGREE' | 'DECLINE'; place_ids?: string[]; destination_id?: string }) =>
  call<{ feedback: ShareState }>(path(ledgerId), { body, session: true });

export interface QuickCosts {
  destination_id: string; start_date: string; end_date: string; party_size: number;
  /** Whole taka by the Cost Splitter's eight categories; a category nobody paid for is left out. */
  totals: Record<string, number>;
  place_ids: string[];
}
export const sendQuickCosts = (body: QuickCosts) => call<{ received: boolean }>('/api/v1/trip-costs', { body, session: true });
