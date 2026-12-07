import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookmarkPlus, CheckCircle2, Loader2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useSession } from '../../context/SessionContext';
import { ApiError, newIdempotencyKey } from '../../api/client';
import { createTripBrief } from '../../api/tripBriefs';
import { keepBrief } from '../../offline/briefStore';
import { SignInLink } from '../common/SignInLink';
import { SlowNetworkHint, describeError } from '../common/StatusViews';
import { formatCalendarDate, pick } from '../../utils/format';
import { BRIEF_LIMITS, length } from '../../utils/tripBriefs';
import type { Estimate, EstimateRequest, TripBrief } from '../../types/planner';
import { Button } from '@/components/ui/button';

const inputClass =
  'w-full min-w-0 rounded-md border border-input bg-transparent px-3 py-2 text-base md:text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive dark:bg-input/30 disabled:opacity-50';
const labelClass = 'text-xs font-bold text-on-surface-variant dark:text-on-dark-muted';
const muted = 'text-on-surface-variant dark:text-on-dark-muted';

/**
 * "Save as trip brief" under an estimate (E09). The server calculates the estimate again from the
 * same trip and stores that snapshot (API.md 5.24.3); a retry of one save reuses its Idempotency-Key.
 * Contacts are added on the brief's own page.
 */
export const SaveBriefPanel: React.FC<{ estimate: Estimate; request: EstimateRequest; outdated: boolean }> = ({ estimate, request, outdated }) => {
  const { language, t } = useLanguage();
  const { session, status } = useSession();
  const defaultTitle = `${pick(language, estimate.destination.name.bn, estimate.destination.name.en)} · ${formatCalendarDate(estimate.trip.start_date, language)}`;
  const [title, setTitle] = useState(defaultTitle);
  const [titleTouched, setTitleTouched] = useState(false);
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [saved, setSaved] = useState<TripBrief | null>(null);
  // One key per estimate: retrying the same save returns the same brief instead of a second one.
  const key = useRef(newIdempotencyKey());
  const requestKey = JSON.stringify(request);

  useEffect(() => {
    key.current = newIdempotencyKey();
    setSaved(null);
    setProblem(null);
    if (!titleTouched) setTitle(defaultTitle);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey]);

  useEffect(() => {
    if (!titleTouched) setTitle(defaultTitle);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language]);

  if (status === 'loading') return null;

  if (session.kind !== 'member') {
    return (
      <div className="tonal-card p-6 flex flex-col gap-2">
        <h3 className="flex items-center gap-2 text-base font-bold font-title text-on-surface dark:text-on-dark">
          <BookmarkPlus size={18} aria-hidden="true" />
          {t('ভ্রমণ সংক্ষেপ হিসেবে সংরক্ষণ', 'Save as a trip brief')}
        </h3>
        <p className={`text-sm ${muted}`}>
          {t(
            'সাইন ইন করলে এই হিসাব নোট ও প্রয়োজনীয় যোগাযোগসহ সংরক্ষণ করতে পারবেন, আর ইন্টারনেট ছাড়াও খুলতে পারবেন।',
            'Sign in to save this estimate with your notes and useful contacts, and open it without internet.',
          )}
        </p>
        <SignInLink className="self-start min-h-11 inline-flex items-center text-sm font-semibold text-primary underline underline-offset-4">
          {t('সাইন ইন করুন', 'Sign in')}
        </SignInLink>
      </div>
    );
  }

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy || outdated) return;
    const trimmed = title.trim();
    if (!trimmed || length(trimmed) > BRIEF_LIMITS.title) {
      setProblem(t('১ থেকে ১২০ অক্ষরের একটি নাম দিন।', 'Enter a title of 1 to 120 characters.'));
      return;
    }
    if (length(notes) > BRIEF_LIMITS.notes) {
      setProblem(t('নোট ২,০০০ অক্ষরের মধ্যে রাখুন।', 'Keep the notes within 2,000 characters.'));
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      const brief = await createTripBrief({ title: trimmed, trip: request, notes: notes.trim() || null, contacts: [] }, key.current);
      await keepBrief(session.userId, brief);
      setSaved(brief);
    } catch (error) {
      if (error instanceof ApiError && error.code === 'TRIP_BRIEF_LIMIT') {
        setProblem(t('আপনার ৫০টি ভ্রমণ সংক্ষেপ আছে। নতুনটি রাখতে একটি মুছে দিন।', 'You have 50 trip briefs. Delete one to save another.'));
      } else if (error instanceof ApiError && error.status === 422) {
        setProblem(t('ভ্রমণের তথ্য আর বৈধ নয় (যেমন তারিখ পেরিয়ে গেছে)। আবার হিসাব করে চেষ্টা করুন।', 'The trip details are no longer valid (for example, the date has passed). Calculate again and retry.'));
      } else {
        setProblem(describeError(error, t));
      }
    } finally {
      setBusy(false);
    }
  };

  if (saved) {
    return (
      <div role="status" className="tonal-card p-6 flex flex-col gap-2 border-primary/40">
        <p className="flex items-center gap-2 text-base font-bold font-title text-on-surface dark:text-on-dark">
          <CheckCircle2 size={18} className="text-primary" aria-hidden="true" />
          {t('ভ্রমণ সংক্ষেপ সংরক্ষিত হয়েছে', 'Trip brief saved')}
        </p>
        <p className={`text-sm ${muted}`}>
          {t('এটি এই ডিভাইসেও রাখা আছে, তাই ইন্টারনেট ছাড়াও খোলা যাবে।', 'It is also kept on this device, so it opens without internet.')}
        </p>
        <Link to={`/trips/${saved.id}`} className="self-start min-h-11 inline-flex items-center text-sm font-semibold text-primary underline underline-offset-4">
          {t('ভ্রমণ সংক্ষেপ খুলুন (যোগাযোগ যোগ করুন)', 'Open the trip brief (add contacts)')}
        </Link>
      </div>
    );
  }

  return (
    <form onSubmit={save} noValidate className="tonal-card p-6 flex flex-col gap-4">
      <h3 className="flex items-center gap-2 text-base font-bold font-title text-on-surface dark:text-on-dark">
        <BookmarkPlus size={18} aria-hidden="true" />
        {t('ভ্রমণ সংক্ষেপ হিসেবে সংরক্ষণ', 'Save as a trip brief')}
      </h3>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="brief-title" className={labelClass}>
          {t('নাম', 'Title')}
        </label>
        <input
          id="brief-title"
          value={title}
          maxLength={BRIEF_LIMITS.title}
          onChange={(e) => {
            setTitle(e.target.value);
            setTitleTouched(true);
          }}
          className={`${inputClass} h-11`}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="brief-notes" className={labelClass}>
          {t('নোট (ঐচ্ছিক)', 'Notes (optional)')}
        </label>
        <textarea id="brief-notes" rows={3} value={notes} maxLength={BRIEF_LIMITS.notes} onChange={(e) => setNotes(e.target.value)} className={inputClass} />
      </div>
      {outdated && (
        <p className={`text-sm ${muted}`}>{t('আপনি তথ্য বদলেছেন; সংরক্ষণের আগে আবার হিসাব করুন।', 'You changed the trip; calculate again before saving.')}</p>
      )}
      {problem && (
        <p role="alert" className="rounded-xl border p-3 text-sm bg-red-50 border-red-200 text-red-900 dark:bg-red-950/30 dark:border-red-900/50 dark:text-red-200">
          {problem}
        </p>
      )}
      <div className="flex flex-col gap-2">
        <Button type="submit" className="self-start" disabled={busy || outdated}>
          {busy ? <Loader2 className="animate-spin" aria-hidden="true" /> : <BookmarkPlus aria-hidden="true" />}
          {busy ? t('সংরক্ষণ করা হচ্ছে…', 'Saving…') : t('সংরক্ষণ করুন', 'Save')}
        </Button>
        <SlowNetworkHint active={busy} />
      </div>
    </form>
  );
};
