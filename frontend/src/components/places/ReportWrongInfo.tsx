import React, { useId, useState } from 'react';
import { Flag } from 'lucide-react';
import {
  INFO_REPORT_NOTE_MAX,
  INFO_REPORT_REASONS,
  reportWrongInfo,
  reportWrongInfoAsGuest,
  type InfoReportReason,
} from '../../api/places';
import { reportFailure, type ReportFailure } from '../../api/reports';
import { useLanguage } from '../../context/LanguageContext';
import { useSession } from '../../context/SessionContext';
import { useOnlineStatus } from '../../hooks/useNetworkState';
import { SlowNetworkHint } from '../common/StatusViews';
import { TURNSTILE_SITE_KEY, TurnstileWidget } from '../reviews/TurnstileWidget';

/**
 * "Report wrong info" on a place or a listing (#266 scope 8). Members and guests can both send one; staff check it,
 * and the record never changes by itself. `name` tells a screen reader which record the button belongs to.
 */
export const ReportWrongInfo: React.FC<{ target: 'place' | 'listing'; targetId: string; name: string }> = ({ target, targetId, name }) => {
  const { t, language } = useLanguage();
  const { session } = useSession();
  const online = useOnlineStatus();
  const id = useId();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<InfoReportReason>('closed');
  const [note, setNote] = useState('');
  const [token, setToken] = useState<string | null>(null);
  const [challengeKey, setChallengeKey] = useState(0);
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const member = session.kind === 'member';

  const failureText = (kind: ReportFailure): string => {
    switch (kind) {
      case 'duplicate':
        return t('এই তথ্য নিয়ে আপনার একটি অভিযোগ ইতিমধ্যে খোলা আছে।', 'You already have an open report about this.');
      case 'rate_limited':
        return t('অনেকগুলো অভিযোগ পাঠানো হয়েছে। কিছুক্ষণ পরে আবার চেষ্টা করুন।', 'Too many reports were sent. Try again in a while.');
      case 'restricted':
        return t('আপনার অ্যাকাউন্টে এখন অভিযোগ পাঠানো বন্ধ আছে।', 'Your account cannot send reports right now.');
      case 'challenge':
        return t('নিরাপত্তা যাচাই ব্যর্থ হয়েছে। আবার চেষ্টা করুন।', 'The security check failed. Try again.');
      case 'offline':
        return t('সার্ভারের সাথে সংযোগ করা যায়নি।', 'Could not reach the server.');
      default:
        return t('অভিযোগ পাঠানো যায়নি।', 'The report could not be sent.');
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!member && TURNSTILE_SITE_KEY && !token) {
      setStatus({ ok: false, text: failureText('challenge') });
      return;
    }
    setBusy(true);
    setStatus(null);
    try {
      const input = { target, targetId, reason, note };
      if (member) await reportWrongInfo(input);
      else await reportWrongInfoAsGuest({ ...input, turnstileToken: token });
      setStatus({ ok: true, text: t('ধন্যবাদ। কর্মীরা তথ্যটি যাচাই করবেন।', 'Thank you. Staff will check this.') });
      setOpen(false);
      setNote('');
    } catch (error) {
      setStatus({ ok: false, text: failureText(reportFailure(error)) });
    } finally {
      setBusy(false);
      setToken(null);
      setChallengeKey((key) => key + 1); // a Turnstile token works once
    }
  };

  const field = 'min-h-11 rounded-md border border-border bg-card px-2 text-sm text-foreground';
  return (
    <div className="flex flex-col gap-2 text-xs">
      {status && (
        <p role={status.ok ? 'status' : 'alert'} className={status.ok ? 'text-primary' : 'text-destructive'}>
          {status.text}
        </p>
      )}
      {!open ? (
        <button
          type="button"
          disabled={!online}
          title={online ? undefined : t('অনলাইনে এলে জানাতে পারবেন', 'You can report this when you are online')}
          onClick={() => {
            setOpen(true);
            setStatus(null);
          }}
          className="inline-flex min-h-11 items-center gap-1.5 self-start text-muted-foreground hover:underline disabled:opacity-60"
        >
          <Flag size={13} aria-hidden="true" />
          {t('ভুল তথ্য জানান', 'Report wrong info')}
          <span className="sr-only">: {name}</span>
        </button>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-2 rounded-lg bg-muted p-3">
          <label htmlFor={`${id}-reason`} className="font-bold">
            {t('কী ভুল?', 'What is wrong?')}
          </label>
          <select id={`${id}-reason`} autoFocus value={reason} onChange={(event) => setReason(event.target.value as InfoReportReason)} className={field}>
            {INFO_REPORT_REASONS.map((item) => (
              <option key={item.value} value={item.value}>
                {language === 'bn' ? item.bn : item.en}
              </option>
            ))}
          </select>
          <label htmlFor={`${id}-note`} className="font-bold">
            {t('বিস্তারিত (ঐচ্ছিক)', 'Note (optional)')}
          </label>
          <textarea id={`${id}-note`} rows={2} maxLength={INFO_REPORT_NOTE_MAX} value={note} onChange={(event) => setNote(event.target.value)} className={`${field} py-2`} />
          <p className="text-muted-foreground">{t('ফোন নম্বর বা ব্যক্তিগত তথ্য লিখবেন না।', 'Do not write a phone number or personal details.')}</p>
          {!member && TURNSTILE_SITE_KEY && <TurnstileWidget key={challengeKey} action="guest-report" onToken={setToken} />}
          <SlowNetworkHint active={busy} />
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={busy} className="min-h-11 rounded-full bg-primary px-4 font-bold text-primary-foreground disabled:opacity-50">
              {t('পাঠান', 'Send report')}
            </button>
            <button type="button" onClick={() => setOpen(false)} className="min-h-11 rounded-full border border-border px-4">
              {t('বাতিল', 'Cancel')}
            </button>
          </div>
        </form>
      )}
    </div>
  );
};
