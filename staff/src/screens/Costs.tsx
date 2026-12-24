import { useCallback, useEffect, useState } from 'react';
import { decideCostCandidate, getCostCandidates, getPlannerItems, useCostCandidate as makeDraftPrice } from '../api';
import { errorText } from '../logic';
import type { CostCandidate, CostStatus, Lang, PlannerItemRow } from '../types';
import { Notice, makeT, type T } from '../ui';

/**
 * Real trip costs (#267; Cost-Splitter-System-Design 16.6). Each report is anonymous and came from a ledger whose
 * members all agreed, or from the quick form. Nothing here changes a price: "Use as community price" writes a draft
 * that still has to be published, and a trip sealed for the accuracy check can never be used.
 */
export function Costs({ lang }: { lang: Lang }) {
  const t = makeT(lang);
  const [status, setStatus] = useState<CostStatus>('NEW');
  const [origin, setOrigin] = useState('');
  const [items, setItems] = useState<CostCandidate[] | null>(null);
  const [next, setNext] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(
    async (after?: string | null) => {
      try {
        const page = await getCostCandidates({ status, origin, after });
        setItems((now) => (after && now ? [...now, ...page.items] : page.items));
        setNext(page.next_cursor);
        setError(null);
      } catch (failure) {
        setError(errorText(failure, lang));
      }
    },
    [status, origin, lang],
  );
  useEffect(() => {
    setItems(null);
    void load();
  }, [load]);

  const done = async (text: string) => {
    setMessage(text);
    await load();
  };
  const tabs: [CostStatus, string][] = [
    ['NEW', t('নতুন', 'New')],
    ['USED', t('ব্যবহৃত', 'Used')],
    ['DISMISSED', t('বাদ দেওয়া', 'Dismissed')],
  ];
  return (
    <section className="card stack">
      <h2>{t('ভ্রমণের আসল খরচ', 'Real trip costs')}</h2>
      <p className="small muted">{t('নাম ছাড়া রিপোর্ট। এখান থেকে কোনো প্রকাশিত দাম বদলায় না: "কমিউনিটি দাম" শুধু একটি খসড়া বানায়।', 'Anonymous reports. Nothing here changes a published price: "Use as community price" only makes a draft.')}</p>
      <div className="row" role="tablist">
        {tabs.map(([value, label]) => (
          <button key={value} type="button" role="tab" aria-selected={status === value} className={status === value ? 'primary' : 'ghost'} onClick={() => { setMessage(null); setStatus(value); }}>
            {label}
          </button>
        ))}
        <select aria-label={t('উৎস', 'Source')} value={origin} onChange={(e) => setOrigin(e.target.value)}>
          <option value="">{t('সব উৎস', 'All sources')}</option>
          <option value="LEDGER">{t('খরচের খাতা', 'Ledger')}</option>
          <option value="QUICK_FORM">{t('দ্রুত ফর্ম', 'Quick form')}</option>
        </select>
      </div>
      {error && <Notice tone="error">{error}</Notice>}
      {message && <Notice tone="success">{message}</Notice>}
      {items?.length === 0 && <p className="muted">{t('কিছু নেই।', 'Nothing here.')}</p>}
      <ul className="list">
        {items?.map((item) => <li key={item.id} className="card stack"><CandidateCard item={item} lang={lang} /><CandidateActions item={item} lang={lang} onDone={done} /></li>)}
      </ul>
      {next && <button type="button" className="ghost" onClick={() => void load(next)}>{t('আরও', 'More')}</button>}
    </section>
  );
}

const taka = (value: number | string, lang: Lang) => `৳${Math.round(Number(value)).toLocaleString(lang === 'bn' ? 'bn-BD' : 'en-IN')}`;

export function CandidateCard({ item, lang }: { item: CostCandidate; lang: Lang }) {
  const t = makeT(lang);
  const name = (row: { bn: string; en: string }) => (lang === 'bn' ? row.bn : row.en);
  const place = (row: { name_bn: string; name_en: string }) => (lang === 'bn' ? row.name_bn : row.name_en);
  const n = (value: number) => value.toLocaleString(lang === 'bn' ? 'bn-BD' : 'en-IN');
  const planned = new Map((item.plan?.by_category ?? []).map((row) => [row.group, row]));
  return (
    <>
      <div className="row small">
        <span className="tag">{item.origin === 'QUICK_FORM' ? t('দ্রুত ফর্ম', 'Quick form') : t('খরচের খাতা', 'Ledger')}</span>
        {item.sealed && <span className="tag warn">{t('নির্ভুলতা পরীক্ষার জন্য সিল করা', 'Sealed for the accuracy check')}</span>}
        {item.outlier && <span className="tag warn">{t('অস্বাভাবিক বেশি', 'Unusually high')}</span>}
      </div>
      <strong>{item.destination ? place(item.destination) : t('গন্তব্য জানা নেই', 'Destination not known')}</strong>
      <p className="small">
        {item.start_date ? `${item.start_date} – ${item.end_date ?? '?'}` : t('তারিখ নেই', 'No dates')} · {item.days ? t(`${n(item.days)} দিন`, `${item.days} days`) : '—'} · {t(`${n(item.party_size)} জন`, `${item.party_size} people`)}
      </p>
      <p>
        {t('মোট', 'Total')} <strong>{taka(item.total_bdt, lang)}</strong>
        {item.per_person_day_bdt !== null && <> · {t('জনপ্রতি দৈনিক', 'Per person per day')} <strong>{taka(item.per_person_day_bdt, lang)}</strong></>}
      </p>
      <p className="small muted">
        {item.expected_per_person_day_bdt === null
          ? t('তুলনা করার মতো এখনকার দাম নেই।', 'No current price to compare with.')
          : <>{t('এখনকার আনুমানিক (স্ট্যান্ডার্ড, সবচেয়ে কম দামের বিকল্প)', 'Current estimate (standard, lowest-priced options)')}: {taka(item.expected_per_person_day_bdt, lang)}{item.expected_complete === false && ` · ${t('কিছু দাম নেই, তাই কম দেখাচ্ছে', 'some prices are missing, so it is low')}`}</>}
      </p>
      <div className="table-wrap">
        <table>
          <thead><tr><th>{t('ধরন', 'Category')}</th><th>{t('খরচ', 'Spent')}</th><th>{t('পরিকল্পনা', 'Planned')}</th><th>{t('পার্থক্য', 'Difference')}</th></tr></thead>
          <tbody>
            {item.groups.filter((row) => row.total_bdt > 0 || Number(planned.get(row.group)?.planned.expected ?? 0) > 0).map((row) => {
              const plan = planned.get(row.group);
              return <tr key={row.group}><td>{name(row.label)}</td><td>{taka(row.total_bdt, lang)}</td><td>{plan ? taka(plan.planned.expected, lang) : '—'}</td><td>{plan ? `${Number(plan.difference) > 0 ? '+' : ''}${taka(plan.difference, lang)}` : '—'}</td></tr>;
            })}
          </tbody>
        </table>
      </div>
      {item.categories.length > 0 && <p className="small">{item.categories.map((row) => `${name(row.label)} ${taka(row.total_bdt, lang)}`).join(' · ')}</p>}
      {item.places.length > 0 && <p className="small">{t('ঘোরা জায়গা', 'Places visited')}: {item.places.map(place).join(', ')}</p>}
      {item.decision_reason && <p className="small muted">{t('কারণ', 'Reason')}: {item.decision_reason}</p>}
      {item.price_record_ids.length > 0 && <p className="small muted">{t('খসড়া দাম', 'Draft prices')}: {item.price_record_ids.join(', ')}</p>}
    </>
  );
}

type Mode = 'use' | 'dismiss' | 'seal' | null;

export function CandidateActions({ item, lang, onDone }: { item: CostCandidate; lang: Lang; onDone: (text: string) => Promise<void> }) {
  const t = makeT(lang);
  const [mode, setMode] = useState<Mode>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (work: () => Promise<unknown>, text: string) => {
    setBusy(true);
    setError(null);
    try {
      await work();
      await onDone(text);
      setMode(null);
    } catch (failure) {
      setError(errorText(failure, lang));
    } finally {
      setBusy(false);
    }
  };
  if (item.status === 'DISMISSED') return null;
  const canUse = !item.sealed && item.destination !== null;
  return (
    <>
      <div className="row">
        {canUse && <button type="button" onClick={() => setMode(mode === 'use' ? null : 'use')}>{t('কমিউনিটি দাম হিসেবে ব্যবহার', 'Use as community price')}</button>}
        {item.status === 'NEW' && <button type="button" className="ghost" onClick={() => setMode(mode === 'dismiss' ? null : 'dismiss')}>{t('বাদ দিন', 'Dismiss')}</button>}
        {item.status === 'NEW' && !item.sealed && <button type="button" className="ghost" onClick={() => setMode(mode === 'seal' ? null : 'seal')}>{t('নির্ভুলতা পরীক্ষার জন্য সিল', 'Seal for the accuracy check')}</button>}
      </div>
      {error && <Notice tone="error">{error}</Notice>}
      {(mode === 'dismiss' || mode === 'seal') && (
        <form className="stack" onSubmit={(e) => { e.preventDefault(); void run(() => decideCostCandidate(item.id, mode, reason.trim()), mode === 'seal' ? t('সিল করা হয়েছে।', 'Sealed.') : t('বাদ দেওয়া হয়েছে।', 'Dismissed.')); }}>
          {mode === 'seal' && <p className="small">{t('সিল করা রিপোর্ট আর কখনো দাম হবে না, আর সিল খোলা যায় না।', 'A sealed report can never become a price, and the seal cannot be undone.')}</p>}
          <label>{t('কারণ (অডিটে থাকবে)', 'Reason (kept in the audit)')}<input value={reason} minLength={3} maxLength={500} required onChange={(e) => setReason(e.target.value)} /></label>
          <div className="row"><button type="submit" className="primary" disabled={busy || reason.trim().length < 3}>{t('নিশ্চিত করুন', 'Confirm')}</button></div>
        </form>
      )}
      {mode === 'use' && item.destination && <PriceForm item={item} destinationId={item.destination.id} lang={lang} t={t} busy={busy} onSubmit={(body) => run(() => makeDraftPrice(item.id, body), t('খসড়া দাম তৈরি হয়েছে; প্রকাশ হয়নি।', 'Draft price created; it is not published.'))} />}
    </>
  );
}

/** The planner's units and what each must state (backend `app/planner/rules.py`). */
export const UNITS: [string, string, string][] = [
  ['per_person', 'জনপ্রতি', 'Per person'],
  ['per_entry', 'প্রতি প্রবেশ (জনপ্রতি)', 'Per entry, each person'],
  ['per_room', 'প্রতি রুম', 'Per room'],
  ['per_vehicle', 'প্রতি গাড়ি/নৌকা', 'Per vehicle or boat'],
  ['per_meal', 'প্রতি বেলা', 'Per meal'],
  ['per_group', 'প্রতি দল', 'Per group'],
  ['per_day_night', 'প্রতি দিন বা রাত (পুরো দল)', 'Per day or night, whole party'],
  ['per_trip', 'পুরো ভ্রমণে একবার (পুরো দল)', 'Once per trip, whole party'],
];
export const CAPACITY_UNITS = new Set(['per_room', 'per_vehicle', 'per_group']);
export const BASIS_UNITS = new Set(['per_group', 'per_day_night']);
export interface PriceInput { item_id: string; tier: string; unit: string; capacity?: number; basis?: string; low: number; expected: number; high: number; note?: string }

function PriceForm({ item, destinationId, lang, t, busy, onSubmit }: { item: CostCandidate; destinationId: string; lang: Lang; t: T; busy: boolean; onSubmit: (body: PriceInput) => Promise<void> }) {
  const [rows, setRows] = useState<PlannerItemRow[] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [form, setForm] = useState({ item: '', tier: 'standard', unit: 'per_person', capacity: '', basis: 'day', low: '', expected: '', high: '', note: '' });
  useEffect(() => {
    getPlannerItems(destinationId).then(setRows).catch((failure) => setFailed(errorText(failure, lang)));
  }, [destinationId, lang]);
  const set = (part: Partial<typeof form>) => setForm((now) => ({ ...now, ...part }));
  const amounts = [form.low, form.expected, form.high].map(Number);
  const ordered = [form.low, form.expected, form.high].every((v) => /^\d+$/.test(v)) && amounts[0] <= amounts[1] && amounts[1] <= amounts[2] && amounts[2] > 0;
  const ready = Boolean(form.item) && ordered && (!CAPACITY_UNITS.has(form.unit) || Number(form.capacity) >= 1);
  return (
    <form className="stack" onSubmit={(e) => {
      e.preventDefault();
      void onSubmit({
        item_id: form.item, tier: form.tier, unit: form.unit, low: amounts[0], expected: amounts[1], high: amounts[2],
        ...(CAPACITY_UNITS.has(form.unit) ? { capacity: Number(form.capacity) } : {}), ...(BASIS_UNITS.has(form.unit) ? { basis: form.basis } : {}), ...(form.note.trim() ? { note: form.note.trim() } : {}),
      });
    }}>
      <p className="small muted">{t(`মোট খরচ ${item.party_size} জনের; একটি জিনিসের দাম বের করে লিখুন। উৎস ও "কমিউনিটি" চিহ্ন নিজে থেকেই বসবে।`, `The totals are for ${item.party_size} people; work out the price of one item. The source and the "community" mark are filled in for you.`)}</p>
      {failed && <Notice tone="error">{failed}</Notice>}
      {rows?.length === 0 && <Notice>{t('এই গন্তব্যে এখনো দামের কোনো আইটেম নেই।', 'This destination has no priced items yet.')}</Notice>}
      <label>{t('কোন আইটেম', 'Item')}
        <select value={form.item} required onChange={(e) => set({ item: e.target.value })}>
          <option value="">{t('বেছে নিন', 'Choose')}</option>
          {rows?.map((row) => <option key={row.id} value={row.id}>{lang === 'bn' ? row.name_bn : row.name_en} ({row.category})</option>)}
        </select>
      </label>
      <div className="row">
        <label>{t('মান', 'Tier')}<select value={form.tier} onChange={(e) => set({ tier: e.target.value })}><option value="economy">{t('ইকোনমি', 'Economy')}</option><option value="standard">{t('স্ট্যান্ডার্ড', 'Standard')}</option><option value="premium">{t('প্রিমিয়াম', 'Premium')}</option></select></label>
        <label>{t('একক', 'Unit')}<select value={form.unit} onChange={(e) => set({ unit: e.target.value })}>{UNITS.map(([value, bn, en]) => <option key={value} value={value}>{t(bn, en)}</option>)}</select></label>
        {CAPACITY_UNITS.has(form.unit) && <label>{t('কতজনের জায়গা', 'Fits how many')}<input inputMode="numeric" value={form.capacity} onChange={(e) => set({ capacity: e.target.value })} /></label>}
        {BASIS_UNITS.has(form.unit) && <label>{t('কত সময়ের', 'Charged by')}<select value={form.basis} onChange={(e) => set({ basis: e.target.value })}><option value="day">{t('দিন', 'Day')}</option><option value="night">{t('রাত', 'Night')}</option><option value="trip">{t('পুরো ভ্রমণ', 'Trip')}</option></select></label>}
      </div>
      <div className="row">
        <label>{t('সর্বনিম্ন (৳)', 'Low (৳)')}<input inputMode="numeric" value={form.low} onChange={(e) => set({ low: e.target.value })} /></label>
        <label>{t('সাধারণ (৳)', 'Expected (৳)')}<input inputMode="numeric" value={form.expected} onChange={(e) => set({ expected: e.target.value })} /></label>
        <label>{t('সর্বোচ্চ (৳)', 'High (৳)')}<input inputMode="numeric" value={form.high} onChange={(e) => set({ high: e.target.value })} /></label>
      </div>
      <label>{t('কীভাবে হিসাব করলেন (ঐচ্ছিক)', 'How you worked it out (optional)')}<input value={form.note} maxLength={1000} onChange={(e) => set({ note: e.target.value })} /></label>
      <div className="row"><button type="submit" className="primary" disabled={busy || !ready}>{t('খসড়া দাম তৈরি করুন', 'Create draft price')}</button></div>
    </form>
  );
}
