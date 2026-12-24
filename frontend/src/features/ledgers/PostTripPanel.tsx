/**
 * After the trip (#267): "Close the expense record and share costs?" to the organisers, and "Post-trip data
 * pending" to everyone in the ledger until the group shares or anyone says no. Shown on the ledger and, because the
 * tour's Budget tab is the same view, on the tour.
 */

import React, { useState } from 'react';
import { ApiError } from '../../api/client';
import { closeLedger } from '../../api/ledgers';
import { answerShare, getShareState, type ShareState } from '../../api/tripCosts';
import { Notice, primaryButtonClass } from '../../components/auth/AccountUi';
import { useLanguage } from '../../context/LanguageContext';
import { useApiResource } from '../../hooks/useApiResource';
import { DestinationChoice, PlacesVisited } from './TripChoices';
import { panel, useLedgerContext } from './LedgerView';
import { digits } from './money';
import { ledgerError } from './text';

export type ShareStep = 'close' | 'offer' | 'blocked' | 'wait_organiser' | 'answer' | 'wait_others';

/** What this person can do now. Only organisers may ask the group; after that each member answers once. */
export function shareStep(state: ShareState, open: boolean, organiser: boolean): ShareStep {
  if (state.offered) return state.you_agreed ? 'wait_others' : 'answer';
  if (!organiser) return 'wait_organiser';
  if (state.blocked) return 'blocked';
  return open ? 'close' : 'offer';
}

export const PostTripPanel: React.FC = () => {
  const ctx = useLedgerContext();
  const summary = ctx.summary!;
  const { t, language } = useLanguage();
  const { data: state, reload } = useApiResource(() => getShareState(ctx.ledgerId), [ctx.ledgerId, summary.ledger.seq, summary.ledger.state]);
  const [destination, setDestination] = useState('');
  const [places, setPlaces] = useState<string[]>([]);
  const [confirmClose, setConfirmClose] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  if (done) return <Notice tone="success">{done}</Notice>;
  if (!summary.ledger.post_trip_pending) return null;

  const run = async (work: () => Promise<unknown>, after?: (result: unknown) => void) => {
    setBusy(true);
    setError(null);
    try {
      after?.(await work());
      await ctx.reload();
      reload();
    } catch (problem) {
      if (problem instanceof ApiError && problem.code === 'INVALID_TRANSITION' && problem.details?.remaining) setConfirmClose(true);
      else setError(ledgerError(t, problem));
    } finally {
      setBusy(false);
    }
  };
  const thanks = t('ধন্যবাদ! নাম ছাড়া মোট খরচ পাঠানো হয়েছে।', 'Thank you! The totals were sent, without names.');
  const refused = t('ঠিক আছে। কিছু শেয়ার করা হয়নি।', 'All right. Nothing was shared.');
  const decline = (
    <button type="button" disabled={busy} className="rounded-full border px-4 min-h-11" onClick={() => void run(() => answerShare(ctx.ledgerId, { action: 'DECLINE' }), () => setDone(refused))}>
      {t('না, শেয়ার করব না', "No, don't share")}
    </button>
  );
  const send = (action: 'OFFER' | 'AGREE') =>
    run(() => answerShare(ctx.ledgerId, { action, place_ids: places, ...(destination ? { destination_id: destination } : {}) }), (result) => {
      if ((result as { feedback: ShareState }).feedback.outcome === 'SHARED') setDone(thanks);
    });
  const step = state && shareStep(state, summary.ledger.state === 'OPEN', summary.permissions.includes('ledger.close'));
  const destinationIds = state?.destinations.length ? state.destinations.map((d) => d.id) : destination ? [destination] : [];
  const what = t(
    'শেয়ার হবে শুধু গন্তব্য, তারিখ, কতজন, ধরন অনুযায়ী মোট খরচ ও বাজেটের সাথে তুলনা। কারও নাম, নোট বা রসিদ নয়। দলের সবাই রাজি হলে তবেই পাঠানো হবে।',
    'Only the destination, dates, number of people, totals by category and the comparison with your budget are shared. No names, notes or receipts. It is sent only if everyone agrees.',
  );
  return (
    <section className={`${panel} border-2 border-amber-600`} aria-labelledby="post-trip">
      <h2 id="post-trip" className="text-lg font-bold">{step === 'close' ? t('খাতা বন্ধ করে খরচ শেয়ার করবেন?', 'Close the expense record and share costs?') : t('ভ্রমণের পরের তথ্য বাকি আছে', 'Post-trip data pending')}</h2>
      {error && <Notice tone="error">{error}</Notice>}
      {!step && <p>{t('ভ্রমণ শেষ। এই অংশ দেখতে সংযোগ দরকার।', 'The trip is over. This part needs a connection.')}</p>}
      {step === 'close' && (
        <>
          <p>{t('ভ্রমণ শেষ। আসল খরচ জানলে অন্যদের বাজেট করা সহজ হয়।', 'The trip is over. Real costs help others plan their budget.')} {what}</p>
          {confirmClose && <Notice tone="info">{t('এখনো দেনা-পাওনা বাকি আছে। খাতা বন্ধ করলেও পাওয়া টাকা লেখা যাবে।', 'There are still unsettled balances. You can record money received after closing.')}</Notice>}
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} className={`${primaryButtonClass} px-4`} onClick={() => void run(() => closeLedger(ctx.ledgerId, confirmClose))}>{confirmClose ? t('তবুও খাতা বন্ধ করুন', 'Close anyway') : t('খাতা বন্ধ করে এগিয়ে যান', 'Close the ledger and continue')}</button>
            {decline}
          </div>
        </>
      )}
      {(step === 'offer' || step === 'answer') && (
        <>
          <p>{step === 'offer' ? t('আসল খরচ জানলে অন্যদের বাজেট করা সহজ হয়।', 'Real costs help others plan their budget.') : t('আয়োজক ভ্রমণের মোট খরচ শেয়ার করতে চান। আপনি রাজি?', "The organiser would like to share the trip's totals. Do you agree?")} {what}</p>
          {step === 'offer' && state!.destinations.length === 0 && <DestinationChoice value={destination} onChange={(id) => { setDestination(id); setPlaces([]); }} />}
          <PlacesVisited destinationIds={destinationIds} chosen={places} onChange={setPlaces} />
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} className={`${primaryButtonClass} px-4`} onClick={() => void send(step === 'offer' ? 'OFFER' : 'AGREE')}>{step === 'offer' ? t('আমি রাজি, সবাইকে জিজ্ঞেস করুন', 'I agree, ask everyone') : t('রাজি', 'I agree')}</button>
            {decline}
          </div>
        </>
      )}
      {step === 'blocked' && (
        <>
          <p>{state!.blocked === 'NO_EXPENSES'
            ? t('এই খাতায় কোনো খরচ লেখা নেই। শেয়ার করতে চাইলে আগে খরচ যোগ করুন।', 'This ledger has no expenses. Add them first if you want to share.')
            : t('কয়েকজন এখনো নিজের অ্যাকাউন্ট দিয়ে যোগ দেননি, তাই তাঁদের সম্মতি নেওয়া যায় না। তাঁরা যোগ দিলে শেয়ার করা যাবে।', "Some people haven't joined with their own account, so they can't agree. You can share once they join.")}</p>
          <div>{decline}</div>
        </>
      )}
      {step === 'wait_organiser' && <p>{t('আয়োজক এখনো ঠিক করেননি এই ভ্রমণের মোট খরচ শেয়ার করা হবে কি না।', "The organiser hasn't decided yet whether to share this trip's totals.")}</p>}
      {step === 'wait_others' && (
        <>
          <p>{t(`আপনি রাজি হয়েছেন। ${digits(state!.needed, language)} জনের মধ্যে ${digits(state!.agreed, language)} জন রাজি।`, `You agreed. ${state!.agreed} of ${state!.needed} people have agreed.`)}</p>
          <div>{decline}</div>
        </>
      )}
    </section>
  );
};
