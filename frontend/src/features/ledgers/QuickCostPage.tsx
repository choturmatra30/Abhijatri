/** `/trip-costs`: what a finished trip really cost, for a member who did not use a ledger (#267). */

import React, { useState } from 'react';
import { sendQuickCosts } from '../../api/tripCosts';
import { Notice, primaryButtonClass } from '../../components/auth/AccountUi';
import { useLanguage } from '../../context/LanguageContext';
import { currentDisplayDate } from '../../utils/format';
import { field } from './ExpenseForm';
import { MemberOnly } from './LedgerPages';
import { BackToLedgers, panel } from './LedgerView';
import { DestinationChoice, PlacesVisited } from './TripChoices';
import { readQuickForm, type QuickForm, type QuickProblem } from './quickCosts';
import { CATEGORY_LABELS, ledgerError } from './text';

const PROBLEMS: Record<QuickProblem, readonly [string, string]> = {
  destination: ['কোথায় গিয়েছিলেন বেছে নিন।', 'Choose where you went.'],
  dates: ['শুরু ও শেষের তারিখ দিন; শেষের তারিখ শুরুর আগে নয়।', 'Give both dates, with the end not before the start.'],
  future: ['ভ্রমণ শেষ হওয়ার পর খরচ পাঠান।', 'Send the costs after the trip has ended.'],
  old: ['এক বছরের বেশি পুরোনো ভ্রমণের খরচ নেওয়া হয় না।', 'Trips more than a year old are not accepted.'],
  long: ['সর্বোচ্চ ৬০ দিনের ভ্রমণ দেওয়া যায়।', 'A trip can be at most 60 days.'],
  party: ['কতজন ছিলেন লিখুন (১ থেকে ৩০)।', 'Enter how many people went (1 to 30).'],
  amount: ['পুরো টাকায় সংখ্যা লিখুন, সর্বোচ্চ ৳১,০০,০০,০০০।', 'Write whole taka, at most ৳1,00,00,000.'],
  empty: ['অন্তত একটি ধরনের মোট খরচ লিখুন।', 'Enter the total for at least one category.'],
};
const EMPTY: QuickForm = { destinationId: '', start: '', end: '', party: '', totals: {}, placeIds: [] };

export const QuickCostPage: React.FC = () => <MemberOnly><QuickCosts /></MemberOnly>;

const QuickCosts: React.FC = () => {
  const { t } = useLanguage();
  const [form, setForm] = useState<QuickForm>(EMPTY);
  const [problem, setProblem] = useState<{ problem: QuickProblem; category?: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const change = (part: Partial<QuickForm>) => { setForm((now) => ({ ...now, ...part })); setProblem(null); };
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    const read = readQuickForm(form, currentDisplayDate());
    if ('problem' in read) { setProblem(read); return; }
    setBusy(true);
    try {
      await sendQuickCosts(read.body);
      setSent(true);
    } catch (failure) {
      setError(ledgerError(t, failure));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="max-w-xl flex flex-col gap-4 pb-12">
      <BackToLedgers />
      <h1 className="text-3xl font-bold">{t('ভ্রমণে আসলে কত খরচ হলো?', 'What did your trip really cost?')}</h1>
      {sent ? (
        <div className={panel}>
          <Notice tone="success">{t('ধন্যবাদ! আপনার হিসাব পাঠানো হয়েছে। টিম দেখে তবেই ব্যবহার করবে।', 'Thank you! Your costs were sent. The team checks them before any use.')}</Notice>
          <button type="button" className="underline self-start min-h-11" onClick={() => { setForm(EMPTY); setSent(false); }}>{t('আরেকটি ভ্রমণের খরচ দিন', 'Add another trip')}</button>
        </div>
      ) : (
        <form className={panel} onSubmit={(e) => void submit(e)} noValidate>
          <p className="text-sm">{t('খাতা ব্যবহার করে থাকলে এই ফর্ম লাগবে না; খাতা থেকেই শেয়ার করুন। এখানে পুরো দলের মোট খরচ লিখুন। আপনার নাম পাঠানো বা দেখানো হয় না।', 'If you used a ledger you do not need this form; share from the ledger. Write the totals for the whole group. Your name is not kept with them or shown.')}</p>
          <DestinationChoice required value={form.destinationId} invalid={problem?.problem === 'destination'} onChange={(destinationId) => change({ destinationId, placeIds: [] })} />
          <div className="grid grid-cols-2 gap-2">
            <label className="flex flex-col gap-1"><span className="font-semibold">{t('শুরু', 'Start')}</span><input type="date" className={field} max={currentDisplayDate()} value={form.start} onChange={(e) => change({ start: e.target.value })} /></label>
            <label className="flex flex-col gap-1"><span className="font-semibold">{t('শেষ', 'End')}</span><input type="date" className={field} max={currentDisplayDate()} value={form.end} onChange={(e) => change({ end: e.target.value })} /></label>
          </div>
          <label className="flex flex-col gap-1"><span className="font-semibold">{t('কতজন ছিলেন', 'Number of people')}</span><input className={field} inputMode="numeric" value={form.party} aria-invalid={problem?.problem === 'party'} onChange={(e) => change({ party: e.target.value })} /></label>
          <fieldset className="flex flex-col gap-2">
            <legend className="font-semibold">{t('পুরো দলের মোট খরচ (টাকা)', "The whole group's total (taka)")}</legend>
            <p className="text-sm text-muted-foreground">{t('যা খরচ হয়নি তা ফাঁকা রাখুন।', 'Leave blank what you did not spend on.')}</p>
            <div className="grid sm:grid-cols-2 gap-2">
              {Object.entries(CATEGORY_LABELS).map(([category, [bn, en]]) => (
                <label key={category} className="flex flex-col gap-1 text-sm"><span>{t(bn, en)}</span><input className={field} inputMode="numeric" value={form.totals[category] ?? ''} aria-invalid={problem?.category === category} onChange={(e) => change({ totals: { ...form.totals, [category]: e.target.value } })} /></label>
              ))}
            </div>
          </fieldset>
          <PlacesVisited destinationIds={form.destinationId ? [form.destinationId] : []} chosen={form.placeIds} onChange={(placeIds) => change({ placeIds })} />
          {problem && <Notice tone="error">{problem.category ? `${t(...CATEGORY_LABELS[problem.category])}: ` : ''}{t(...PROBLEMS[problem.problem])}</Notice>}
          {error && <Notice tone="error">{error}</Notice>}
          <button disabled={busy} className={`${primaryButtonClass} px-5 self-start`}>{t('খরচ পাঠান', 'Send the costs')}</button>
        </form>
      )}
    </div>
  );
};
