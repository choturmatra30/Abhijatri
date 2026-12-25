import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, X } from 'lucide-react';
import { getMyVerification } from '../../api/account';
import { useLanguage } from '../../context/LanguageContext';
import { useSession } from '../../context/SessionContext';
import type { VerificationMine } from '../../types';
import { formatTimestamp, localDigits } from '../../utils/format';
import { buttonVariants } from '@/components/ui/button';

/**
 * Tells a signed-in member who is not verified what to do next (#197, #322). It is on Overview at every visit until
 * they are verified; closing it hides it only until they leave the page. An open application shows its state instead,
 * and that card cannot be closed. A rejection says why and what is possible now.
 */
export type InviteCard =
  | { kind: 'invite' }
  | { kind: 'rejected'; reason: { bn: string; en: string } | null; again: string | null; appeal: boolean }
  | { kind: 'renewal'; lapsed: boolean; until: string | null }
  | { kind: 'continue'; done: number; total: number }
  | { kind: 'review' }
  | { kind: 'answer' };

const CLOSABLE: InviteCard['kind'][] = ['invite', 'rejected', 'renewal'];
export const canClose = (card: InviteCard) => CLOSABLE.includes(card.kind);

/** Which card, if any: none for Verified Members with time left, and none for a ban or a revoked verification. */
export function inviteCard(mine: VerificationMine | null): InviteCard | null {
  if (!mine) return null;
  const state = mine.verification?.state;
  const renew = state === 'renewal_due' || state === 'lapsed';
  if (mine.verified_member && !renew) return null;
  const latest = mine.case;
  if (latest?.state === 'draft') {
    return { kind: 'continue', done: latest.required_steps.filter((name) => latest.steps[name]).length, total: latest.required_steps.length };
  }
  if (latest && ['submitted', 'in_review', 'escalated'].includes(latest.state)) return { kind: 'review' };
  if (latest?.state === 'needs_clarification') return { kind: 'answer' };
  if (mine.banned_until || state === 'revoked') return null;
  if (latest?.state === 'rejected') return { kind: 'rejected', reason: latest.decision_reason, again: mine.cooldown_until, appeal: mine.appeal?.open ?? false };
  if (renew) return { kind: 'renewal', lapsed: state === 'lapsed', until: mine.verification?.renewal_due_at ?? null };
  return mine.cooldown_until ? null : { kind: 'invite' };
}

/** #197 kept closes on the device for 7 days; nothing reads those keys any more. */
export function clearOldSnoozes(storage: Pick<Storage, 'length' | 'key' | 'removeItem'>): void {
  const keys = Array.from({ length: storage.length }, (_, index) => storage.key(index));
  keys.forEach((key) => { if (key?.startsWith('abhijatri_verify_invite:')) storage.removeItem(key); });
}
let cleared = false;

export const VerifyInvite: React.FC<{ className?: string }> = ({ className = '' }) => {
  const { t, language } = useLanguage();
  const { session } = useSession();
  const userId = session.kind === 'member' ? session.userId : null;
  const [mine, setMine] = useState<VerificationMine | null>(null);
  const [closed, setClosed] = useState(false);

  useEffect(() => {
    if (!userId) { setMine(null); return undefined; }
    if (!cleared) { cleared = true; try { clearOldSnoozes(localStorage); } catch { /* storage is blocked */ } }
    let live = true;
    getMyVerification().then((value) => { if (live) setMine(value); }).catch(() => undefined); // quiet: this card is optional
    return () => { live = false; };
  }, [userId]);

  const card = inviteCard(mine);
  if (!userId || !card || (closed && canClose(card))) return null;

  const n = (value: number) => localDigits(String(value), language);
  const close = () => {
    setClosed(true);
    document.getElementById('content')?.focus({ preventScroll: true }); // the card is gone; keep focus in the page
  };
  const day = (iso: string) => formatTimestamp(iso, language);
  const text = card.kind === 'invite'
    ? {
      title: t('অভিযাত্রী কমিউনিটিতে যোগ দিতে প্রোফাইল যাচাই করুন', 'Verify your profile to join the Abhijatri community'),
      body: t('পরিচয় যাচাই হলে আপনি ট্যুর তৈরি করতে ও যোগ দিতে, কমিউনিটিতে পোস্ট করতে পারবেন, আর আপনার রিভিউ কমিউনিটি রেটিংয়ে গোনা হবে।', 'With a verified identity you can create and join tours and post in Community, and your reviews count towards the Community Rating.'),
      action: t('যাচাই সম্পন্ন করুন', 'Complete Verification'),
    }
    : card.kind === 'rejected'
      ? {
        title: t('আপনার আবেদন অনুমোদিত হয়নি', 'Your application was not approved'),
        body: [
          card.reason && t(`কারণ: ${card.reason.bn}`, `Reason: ${card.reason.en}`),
          card.again && t(`${day(card.again)} থেকে আবার আবেদন করতে পারবেন।`, `You can apply again on ${day(card.again)}.`),
        ].filter(Boolean).join(' · '),
        action: card.again ? t('সিদ্ধান্ত দেখুন', 'View decision') : t('আবার আবেদন করুন', 'Apply again'),
      }
    : card.kind === 'renewal'
      ? {
        title: t('আপনার যাচাই নবায়ন করুন', 'Renew your verification'),
        body: card.lapsed
          ? t('আপনার যাচাইয়ের মেয়াদ শেষ হয়েছে। ট্যুর ও কমিউনিটি আবার ব্যবহার করতে নবায়ন করুন।', 'Your verification has expired. Renew it to use Tours and Community again.')
          : t(`আপনার যাচাইয়ের মেয়াদ ${card.until ? `${day(card.until)} তারিখে` : 'শিগগির'} শেষ হবে।`, `Your verification ends ${card.until ? `on ${day(card.until)}` : 'soon'}.`),
        action: t('নবায়ন করুন', 'Renew'),
      }
    : card.kind === 'continue'
      ? {
        title: t('আপনার আবেদন চালিয়ে যান', 'Continue your application'),
        body: t(`${n(card.total)}টি ধাপের ${n(card.done)}টি সম্পন্ন। খসড়া সংরক্ষিত আছে।`, `${card.done} of ${card.total} steps done. Your draft is saved.`),
        action: t('চালিয়ে যান', 'Continue'),
      }
      : card.kind === 'review'
        ? {
          title: t('আবেদন পর্যালোচনায় আছে', 'Your application is under review'),
          body: t('একজন মডারেটর সাধারণত ৪৮ ঘণ্টার মধ্যে দেখেন। সিদ্ধান্ত হলে নোটিফিকেশন ও ইমেইল পাবেন।', 'A moderator usually reviews it within 48 hours. You get a notification and an email when it is decided.'),
          action: t('আবেদন দেখুন', 'View application'),
        }
        : {
          title: t('আপনার উত্তর দরকার', 'Your answer is needed'),
          body: t('মডারেটর আপনার আবেদন নিয়ে একটি প্রশ্ন করেছেন।', 'A moderator has a question about your application.'),
          action: t('উত্তর দিন', 'Answer'),
        };

  return (
    <section aria-labelledby="verify-invite-title" className={`relative rounded-xl border border-forest-primary/30 bg-forest-primary/5 dark:bg-neon-lime/5 dark:border-neon-lime/30 p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center gap-3 ${className}`}>
      <BadgeCheck size={28} className="text-forest-primary dark:text-neon-lime shrink-0" aria-hidden="true" />
      <div className="flex-1 min-w-0 pe-10 sm:pe-0">
        <h2 id="verify-invite-title" className="font-bold">{text.title}</h2>
        <p className="text-sm text-on-surface-variant dark:text-on-dark-muted">{text.body}</p>
      </div>
      <Link to="/verify" className={`${buttonVariants({ size: 'lg' })} self-start sm:self-center shrink-0`}>{text.action}</Link>
      {card.kind === 'rejected' && card.appeal && <Link to="/account/appeals" className="underline font-semibold min-h-11 inline-flex items-center self-start sm:self-center shrink-0">{t('আপিল করুন', 'Appeal')}</Link>}
      {canClose(card) && (
        <button
          type="button" onClick={close}
          aria-label={t('এখন নয়: যাচাইয়ের বার্তাটি বন্ধ করুন', 'Not now: close the verification reminder')}
          className="absolute top-2 end-2 size-11 inline-flex items-center justify-center rounded-full hover:bg-surface-container focus-visible:ring-2 focus-visible:ring-ring sm:static sm:order-last"
        ><X size={18} aria-hidden="true" /></button>
      )}
    </section>
  );
};
