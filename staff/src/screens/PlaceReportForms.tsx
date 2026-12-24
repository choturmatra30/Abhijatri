import { useState } from 'react';
import { transitionPlaceReport } from '../api';
import type { Lang, PlaceReportSubject, QueueItem } from '../types';
import { Notice, makeT } from '../ui';

type Run = (work: () => Promise<string | void>) => Promise<void>;
interface Lease { token: string }

/** "Report wrong info" about a place or a listing (#266): what was reported beside what the public page says now. */
export function PlaceReportBody({ subject, lang }: { subject: PlaceReportSubject; lang: Lang }) {
  const t = makeT(lang);
  const pick = (bn: string, en: string) => (lang === 'bn' ? bn || en : en);
  const now = subject.current;
  const price = now.price_min_bdt === null ? null : `৳${now.price_min_bdt}–${now.price_max_bdt}`;
  return (
    <div className="content-box">
      <div className="row small muted">
        <span className="tag">{subject.state}</span>
        <span>{pick(subject.reason_label.bn, subject.reason_label.en)}</span>
        <span>{subject.source === 'member' ? t('সদস্য', 'Member') : t('অতিথি', 'Guest')}</span>
      </div>
      <p>
        <strong>{pick(subject.target_name_bn, subject.target_name_en)}</strong>
        {subject.target_type === 'listing' && ` · ${pick(subject.place.name_bn, subject.place.name_en)}`}
        {subject.destination && ` · ${pick(subject.destination.name_bn, subject.destination.name_en)}`}
      </p>
      <p className="muted small">ID {subject.target_id}</p>
      {subject.note && <p className="content-text">&ldquo;{subject.note}&rdquo;</p>}
      <p className="small">{t('এখন পাতায় যা আছে', 'What the page says now')}:</p>
      <ul className="small">
        <li>{t('দাম', 'Price')}: {price ?? t('নেই', 'none')}</li>
        {subject.target_type === 'listing' && <li>{t('ফোন', 'Phone')}: {now.phone ?? t('নেই', 'none')}</li>}
        <li>{t('অবস্থান', 'Location')}: {now.latitude === null ? t('নেই', 'none') : `${now.latitude}, ${now.longitude}`}</li>
        <li>{t('যাচাই', 'Verified')}: {now.verified_on} · <a href={now.source_ref} target="_blank" rel="noopener noreferrer">{t('সূত্র', 'Source')}</a></li>
      </ul>
    </div>
  );
}

const RESOLVE_REASONS: [string, string, string][] = [
  ['info-corrected', 'তথ্য সংশোধন হয়েছে', 'Information corrected'],
  ['cannot-confirm', 'নিশ্চিত করা যায়নি', 'Could not be confirmed'],
];
const DISMISS_REASONS: [string, string, string][] = [
  ['info-still-correct', 'তথ্য ঠিকই আছে', 'Information is still correct'],
  ['duplicate-report', 'একই অভিযোগ আগেই নিষ্পত্তি হয়েছে', 'Already handled'],
];

export function PlaceReportForm({ lang, item, subject, lease, busy, run }: { lang: Lang; item: QueueItem; subject: PlaceReportSubject; lease: Lease; busy: boolean; run: Run }) {
  const t = makeT(lang);
  const [note, setNote] = useState('');
  if (subject.state === 'resolved' || subject.state === 'dismissed') return null;
  const go = (to: 'being_checked' | 'resolved' | 'dismissed', reasonCode: string) =>
    run(async () => {
      const result = await transitionPlaceReport(subject.report_id, { to, reasonCode, note: note.trim(), expectedVersion: subject.version, taskId: item.id, leaseToken: lease.token });
      return t(`রিপোর্ট: ${result.state}`, `Report ${result.state}`);
    });
  return (
    <fieldset className="stack decision">
      <legend>{t('তথ্য যাচাই', 'Check the information')}</legend>
      <Notice tone="info">
        {t('এখানে তথ্য বদলায় না। ভুল হলে কনটেন্ট ফাইলে সংশোধন করে আবার সিড করতে হবে।', 'Nothing on the page changes here. A wrong fact is corrected in the content file and seeded again.')}
      </Notice>
      {subject.state === 'open' && (
        <button type="button" className="ghost" disabled={busy} onClick={() => void go('being_checked', 'checking')}>
          {t('"যাচাই চলছে" হিসেবে দেখান', 'Show as "being checked"')}
        </button>
      )}
      <label htmlFor="place-report-note">{t('নোট (ঐচ্ছিক)', 'Note (optional)')}</label>
      <textarea id="place-report-note" rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="row">
        {RESOLVE_REASONS.map(([code, bn, en]) => (
          <button key={code} type="button" className="primary" disabled={busy} onClick={() => void go('resolved', code)}>{t(bn, en)}</button>
        ))}
        {DISMISS_REASONS.map(([code, bn, en]) => (
          <button key={code} type="button" className="ghost" disabled={busy} onClick={() => void go('dismissed', code)}>{t(bn, en)}</button>
        ))}
      </div>
    </fieldset>
  );
}
