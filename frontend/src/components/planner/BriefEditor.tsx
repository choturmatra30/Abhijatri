import React, { useState } from 'react';
import { Loader2, Plus, Save, Trash2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { BRIEF_LIMITS, hasErrors, toContactDrafts, validateBriefDraft, type BriefDraft, type BriefDraftErrors, type ContactDraft } from '../../utils/tripBriefs';
import type { TripBrief } from '../../types/planner';
import { Button } from '@/components/ui/button';

const inputClass =
  'w-full min-w-0 rounded-md border border-input bg-transparent px-3 py-2 text-base md:text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive dark:bg-input/30 disabled:opacity-50';
const labelClass = 'text-xs font-bold text-on-surface-variant dark:text-on-dark-muted';
const errorClass = 'text-xs font-semibold text-red-700 dark:text-red-400';

/** Editing a brief's title, notes and up to five contacts (E09). The estimate itself is not edited. */
export const BriefEditor: React.FC<{
  brief: TripBrief;
  busy: boolean;
  onSave: (draft: BriefDraft) => void;
  onCancel: () => void;
}> = ({ brief, busy, onSave, onCancel }) => {
  const { t } = useLanguage();
  const [draft, setDraft] = useState<BriefDraft>(() => ({ title: brief.title, notes: brief.notes ?? '', contacts: toContactDrafts(brief.contacts) }));
  const [errors, setErrors] = useState<BriefDraftErrors>({});

  const setContact = (index: number, patch: Partial<ContactDraft>) =>
    setDraft((current) => ({ ...current, contacts: current.contacts.map((c, i) => (i === index ? { ...c, ...patch } : c)) }));

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const found = validateBriefDraft(draft, t);
    setErrors(found);
    if (hasErrors(found)) {
      requestAnimationFrame(() => document.querySelector<HTMLElement>('#brief-editor [aria-invalid="true"]')?.focus());
      return;
    }
    onSave(draft);
  };

  const described = (id: string, message?: string) => (message ? `${id}-error` : undefined);

  return (
    <form id="brief-editor" onSubmit={submit} noValidate className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <label htmlFor="edit-title" className={labelClass}>
          {t('নাম', 'Title')}
        </label>
        <input
          id="edit-title"
          value={draft.title}
          maxLength={BRIEF_LIMITS.title}
          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
          aria-invalid={Boolean(errors.title)}
          aria-describedby={described('edit-title', errors.title)}
          className={`${inputClass} h-11`}
        />
        {errors.title && (
          <p id="edit-title-error" className={errorClass}>
            {errors.title}
          </p>
        )}
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="edit-notes" className={labelClass}>
          {t('নোট', 'Notes')}
        </label>
        <textarea
          id="edit-notes"
          rows={4}
          value={draft.notes}
          maxLength={BRIEF_LIMITS.notes}
          onChange={(e) => setDraft({ ...draft, notes: e.target.value })}
          aria-invalid={Boolean(errors.notes)}
          aria-describedby={described('edit-notes', errors.notes)}
          className={inputClass}
        />
        {errors.notes && (
          <p id="edit-notes-error" className={errorClass}>
            {errors.notes}
          </p>
        )}
      </div>

      <fieldset className="flex flex-col gap-3">
        <legend className={`${labelClass} mb-1`}>
          {t('প্রয়োজনীয় যোগাযোগ (সর্বোচ্চ ৫টি)', 'Useful contacts (up to 5)')}
        </legend>
        {draft.contacts.map((contact, index) => {
          const row = errors.contacts?.[index] ?? {};
          const n = index + 1;
          return (
            <div key={index} className="rounded-lg border border-border p-3 grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <label htmlFor={`contact-${index}-name`} className={labelClass}>
                  {t(`যোগাযোগ ${n}: নাম`, `Contact ${n}: name`)}
                </label>
                <input
                  id={`contact-${index}-name`}
                  value={contact.name}
                  maxLength={BRIEF_LIMITS.contactName}
                  onChange={(e) => setContact(index, { name: e.target.value })}
                  aria-invalid={Boolean(row.name)}
                  aria-describedby={described(`contact-${index}-name`, row.name)}
                  className={`${inputClass} h-11`}
                />
                {row.name && (
                  <p id={`contact-${index}-name-error`} className={errorClass}>
                    {row.name}
                  </p>
                )}
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor={`contact-${index}-phone`} className={labelClass}>
                  {t('ফোন (ঐচ্ছিক)', 'Phone (optional)')}
                </label>
                <input
                  id={`contact-${index}-phone`}
                  type="tel"
                  inputMode="tel"
                  autoComplete="off"
                  value={contact.phone}
                  maxLength={BRIEF_LIMITS.contactPhone}
                  onChange={(e) => setContact(index, { phone: e.target.value })}
                  aria-invalid={Boolean(row.phone)}
                  aria-describedby={described(`contact-${index}-phone`, row.phone)}
                  className={`${inputClass} h-11`}
                />
                {row.phone && (
                  <p id={`contact-${index}-phone-error`} className={errorClass}>
                    {row.phone}
                  </p>
                )}
              </div>
              <div className="flex flex-col gap-1.5 sm:col-span-2">
                <label htmlFor={`contact-${index}-note`} className={labelClass}>
                  {t('নোট (ঐচ্ছিক, যেমন "জিপ চালক")', 'Note (optional, e.g. "jeep driver")')}
                </label>
                <input
                  id={`contact-${index}-note`}
                  value={contact.note}
                  maxLength={BRIEF_LIMITS.contactNote}
                  onChange={(e) => setContact(index, { note: e.target.value })}
                  aria-invalid={Boolean(row.note)}
                  aria-describedby={described(`contact-${index}-note`, row.note)}
                  className={`${inputClass} h-11`}
                />
                {row.note && (
                  <p id={`contact-${index}-note-error`} className={errorClass}>
                    {row.note}
                  </p>
                )}
              </div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="justify-self-start text-destructive hover:text-destructive"
                onClick={() => {
                  setDraft((current) => ({ ...current, contacts: current.contacts.filter((_, i) => i !== index) }));
                  setErrors((current) => ({ ...current, contacts: undefined }));
                }}
              >
                <Trash2 aria-hidden="true" />
                {t(`যোগাযোগ ${n} সরান`, `Remove contact ${n}`)}
              </Button>
            </div>
          );
        })}
        {draft.contacts.length < BRIEF_LIMITS.contacts && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="self-start"
            onClick={() => {
              setDraft((current) => ({ ...current, contacts: [...current.contacts, { name: '', phone: '', note: '' }] }));
              requestAnimationFrame(() => document.getElementById(`contact-${draft.contacts.length}-name`)?.focus());
            }}
          >
            <Plus aria-hidden="true" />
            {t('যোগাযোগ যোগ করুন', 'Add a contact')}
          </Button>
        )}
      </fieldset>

      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>
          {busy ? <Loader2 className="animate-spin" aria-hidden="true" /> : <Save aria-hidden="true" />}
          {busy ? t('সংরক্ষণ করা হচ্ছে…', 'Saving…') : t('পরিবর্তন সংরক্ষণ', 'Save changes')}
        </Button>
        <Button type="button" variant="outline" disabled={busy} onClick={onCancel}>
          {t('বাতিল', 'Cancel')}
        </Button>
      </div>
    </form>
  );
};
