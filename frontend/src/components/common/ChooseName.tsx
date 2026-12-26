import React, { useState } from 'react';
import { chooseDisplayName } from '../../api/auth';
import { useLanguage } from '../../context/LanguageContext';
import { useSession } from '../../context/SessionContext';
import { DISPLAY_NAME_MAX, displayNameProblem } from '../../utils/authValidation';
import { Field, Notice, accountErrorMessage, inputClass, primaryButtonClass, problemMessage } from '../auth/AccountUi';

/**
 * #312: some older accounts carry their email address as the name. Other people see "Member" until the owner chooses
 * a real name here. It stays on every page and cannot be closed, but blocks nothing.
 */
export const ChooseName: React.FC = () => {
  const { t } = useLanguage();
  const { refresh } = useSession();
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const problem = displayNameProblem(name);
    if (problem) { setError(problemMessage('display_name', problem, t)); return; }
    setBusy(true); setError(null);
    try { await chooseDisplayName(name.trim()); await refresh(); }
    catch (reason) { setError(accountErrorMessage(reason, t)); }
    finally { setBusy(false); }
  };

  return (
    <div className="mb-6">
      <Notice tone="info">
        <form onSubmit={submit} noValidate className="flex flex-col gap-3">
          <div>
            <h2 className="font-bold">{t('আপনার নাম দিন', 'Choose your name')}</h2>
            <p>{t('আপনার অ্যাকাউন্টের নামের জায়গায় একটি ইমেইল ঠিকানা আছে। তাই অন্যরা এখন শুধু “Member” দেখছেন। যে নামে পরিচিত হতে চান সেটি লিখুন।', 'Your account has an email address where your name should be, so other people only see “Member”. Enter the name you want them to see.')}</p>
          </div>
          <Field id="choose-name" label={t('নাম', 'Name')} error={error ?? undefined}>
            {(a) => <input {...a} type="text" autoComplete="name" maxLength={DISPLAY_NAME_MAX} value={name} disabled={busy} onChange={(event) => setName(event.target.value)} className={inputClass} />}
          </Field>
          <button type="submit" disabled={busy} className={`${primaryButtonClass} px-6 self-start`}>{t('নাম সংরক্ষণ করুন', 'Save name')}</button>
        </form>
      </Notice>
    </div>
  );
};
