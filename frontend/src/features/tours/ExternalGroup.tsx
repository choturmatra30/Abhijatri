/**
 * The optional WhatsApp, Telegram or Messenger group of a confirmed tour (#316, Verified Users Interface 14.4).
 * Phone numbers become visible in such a group, so the warning is read before saving a link and before opening it
 * for the first time. The app's own Discussion stays the place for safety reports and decisions.
 */
import { useState } from 'react';
import { ExternalLink, MessageCircle, Send } from 'lucide-react';
import { ApiError } from '../../api/client';
import { removeExternalGroup, setExternalGroup, type ExternalGroupView, type TourWorkspace } from '../../api/tours';
import { Notice, primaryButtonClass } from '../../components/auth/AccountUi';
import { useLanguage } from '../../context/LanguageContext';
import { useSession } from '../../context/SessionContext';
import { readStored, writeStored } from '../../utils/safeStorage';
import { tourErrorText } from './actions';

type T = (bn: string, en: string) => string;

const APP: Record<ExternalGroupView['app'], readonly [string, string]> = {
  WHATSAPP: ['হোয়াটসঅ্যাপ', 'WhatsApp'], TELEGRAM: ['টেলিগ্রাম', 'Telegram'], MESSENGER: ['মেসেঞ্জার', 'Messenger'],
};

export const groupWarning = (t: T) => t(
  'সেখানে সদস্যরা একে অপরের ফোন নম্বর দেখতে পাবেন। অ্যাপের বাইরের বার্তা অভিযাত্রী মডারেট বা সুরক্ষিত করতে পারে না। নিরাপত্তার রিপোর্ট আর সিদ্ধান্ত এখানেই রাখুন।',
  "Members will see each other's phone numbers there. Abhijatri can't moderate or protect messages outside the app. Keep safety reports and decisions here.",
);

/** Which refusal the link box shows; other failures keep the general message. */
export function groupLinkError(error: unknown, t: T): string {
  const code = error instanceof ApiError ? error.fieldErrors?.find((item) => item.field === 'url')?.code : undefined;
  if (code === 'HOST_NOT_ALLOWED') return t('শুধু WhatsApp, Telegram বা Messenger গ্রুপের লিংক দেওয়া যায়।', 'Only WhatsApp, Telegram or Messenger group links can be added.');
  if (code) return t('লিংকটি ঠিক নেই। গ্রুপের আমন্ত্রণ লিংকটি পুরো কপি করুন, যেমন https://chat.whatsapp.com/…', 'That link is not right. Copy the whole group invite link, for example https://chat.whatsapp.com/…');
  return tourErrorText(error, t);
}

export const canManageGroup = (tour: Pick<TourWorkspace, 'permissions' | 'lifecycle' | 'suspended'>) =>
  tour.permissions.includes('tour.external_group') && ['CONFIRMED', 'ONGOING'].includes(tour.lifecycle) && !tour.suspended;

const seenKey = (userId: string, tourId: string) => `abhijatri_group_seen:${userId}:${tourId}`;

/** "Group chat on WhatsApp · Join". The first tap on this link shows the warning; a changed link asks again. */
export function JoinGroup({ tourId, group, compact = false }: { tourId: string; group: ExternalGroupView; compact?: boolean }) {
  const { t } = useLanguage();
  const { session } = useSession();
  const key = seenKey(session.kind === 'member' ? session.userId : '', tourId);
  const mark = `${group.app}:${group.set_at ?? ''}`;
  const [seen, setSeen] = useState(() => readStored(key) === mark);
  const [asking, setAsking] = useState(false);
  const name = t(...APP[group.app]);
  const Icon = group.app === 'WHATSAPP' ? MessageCircle : Send;
  const look = compact ? 'underline font-semibold text-sm min-h-11 inline-flex items-center gap-1' : `${primaryButtonClass} px-5`;
  const words = compact ? t(`${name} গ্রুপ`, `${name} group`) : t('যোগ দিন', 'Join');
  const newTab = <span className="sr-only"> {t('(নতুন ট্যাবে খোলে)', '(opens in a new tab)')}</span>;
  const leave = () => { writeStored(key, mark); setSeen(true); setAsking(false); };
  return <div className={compact ? 'text-base font-normal' : 'flex flex-col gap-2'}>
    <div className="flex flex-wrap items-center gap-3">
      {!compact && <strong className="inline-flex items-center gap-2"><Icon size={18} aria-hidden="true" />{t(`${name}-এ গ্রুপ চ্যাট`, `Group chat on ${name}`)}</strong>}
      {seen
        ? <a href={group.url} target="_blank" rel="noopener noreferrer" className={look}>{words}<ExternalLink size={14} aria-hidden="true" />{newTab}</a>
        : <button type="button" className={look} aria-expanded={asking} onClick={() => setAsking(!asking)}>{words}</button>}
    </div>
    {asking && !seen && <div role="group" aria-label={t('যোগ দেওয়ার আগে', 'Before you join')} className="rounded-xl border border-border p-3 flex flex-col gap-2 text-sm">
      <p>{groupWarning(t)}</p>
      <div className="flex flex-wrap items-center gap-3">
        <a href={group.url} target="_blank" rel="noopener noreferrer" className={`${primaryButtonClass} px-5`} onClick={leave}>{t(`বুঝেছি, ${name} খুলুন`, `I understand, open ${name}`)}{newTab}</a>
        <button type="button" className="underline min-h-11 px-2" onClick={() => setAsking(false)}>{t('এখন নয়', 'Not now')}</button>
      </div>
    </div>}
    {!compact && <p className="text-sm text-on-surface-variant dark:text-on-dark-muted">{t('যেকোনো সময় ছাড়তে পারেন; এই আলোচনা খোলা থাকবে।', 'Leave it any time; this Discussion stays open.')}</p>}
  </div>;
}

/** The Overview card: members get the link; organisers can add, change or remove it. */
export function ExternalGroupCard({ tour, reload }: { tour: TourWorkspace; reload: () => Promise<void> }) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  const [url, setUrl] = useState('');
  const [understood, setUnderstood] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const group = tour.external_group ?? null;
  const manage = canManageGroup(tour);
  if (!group && !manage) return null;
  const run = async (work: () => Promise<unknown>) => {
    setBusy(true); setError('');
    try { await work(); setOpen(false); setUrl(''); setUnderstood(false); await reload(); }
    catch (reason) { setError(groupLinkError(reason, t)); }
    finally { setBusy(false); }
  };
  return <section id="group-chat" aria-label={t('অ্যাপের বাইরের গ্রুপ', 'Group outside the app')} className="rounded-xl border border-border p-3 flex flex-col gap-2">
    {group && <JoinGroup key={`${group.app}:${group.set_at}`} tourId={tour.public_id} group={group} />}
    {manage && !open && <div className="flex flex-wrap gap-3">
      <button type="button" className="underline font-semibold min-h-11 px-1" onClick={() => { setOpen(true); setError(''); }}>{group ? t('লিংক বদলান', 'Change the link') : t('WhatsApp বা Telegram গ্রুপ যোগ করুন (ঐচ্ছিক)', 'Add a WhatsApp or Telegram group (optional)')}</button>
      {group && <button type="button" disabled={busy} className="underline font-semibold text-error-alert min-h-11 px-1" onClick={() => void run(() => removeExternalGroup(tour.public_id))}>{t('লিংক সরান', 'Remove the link')}</button>}
    </div>}
    {manage && open && <form noValidate className="flex flex-col gap-3 text-sm" onSubmit={(event) => { event.preventDefault(); if (understood && url.trim()) void run(() => setExternalGroup(tour.public_id, { url: url.trim() })); }}>
      <label className="flex flex-col gap-1 font-semibold">{t('গ্রুপের আমন্ত্রণ লিংক', 'Group invite link')}
        <input type="url" inputMode="url" autoComplete="off" autoFocus maxLength={1000} placeholder="https://chat.whatsapp.com/…" value={url} onChange={(event) => { setUrl(event.target.value); setError(''); }} aria-invalid={error ? true : undefined} aria-describedby="group-link-warning" className="w-full rounded-xl border border-surface-muted/40 bg-white/70 dark:bg-dark-surface-2 px-3 py-2.5 text-sm font-normal" />
      </label>
      <p id="group-link-warning">{groupWarning(t)}</p>
      <label className="flex items-center gap-2 min-h-11 font-semibold"><input type="checkbox" className="size-5" checked={understood} onChange={(event) => setUnderstood(event.target.checked)} />{t('আমি বুঝেছি', 'I understand')}</label>
      <div className="flex flex-wrap gap-3">
        <button type="submit" disabled={busy || !understood || !url.trim()} className={`${primaryButtonClass} px-5`}>{t('লিংক সংরক্ষণ করুন', 'Save the link')}</button>
        <button type="button" className="underline min-h-11 px-2" onClick={() => { setOpen(false); setError(''); }}>{t('বাতিল', 'Cancel')}</button>
      </div>
    </form>}
    {error && <Notice tone="error">{error}</Notice>}
  </section>;
}
