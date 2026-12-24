/** The two optional questions of a cost report (#267): which destination, and which of its places were visited. */

import React from 'react';
import { listAllDestinations } from '../../api/destinations';
import { useLanguage } from '../../context/LanguageContext';
import { useApiResource } from '../../hooks/useApiResource';
import { loadPlaces } from '../../offline/placesSource';
import { pick } from '../../utils/format';
import { field } from './ExpenseForm';

export const DestinationChoice: React.FC<{ value: string; onChange: (id: string) => void; required?: boolean; invalid?: boolean }> = ({ value, onChange, required = false, invalid = false }) => {
  const { t, language } = useLanguage();
  const { data, error, reload } = useApiResource((signal) => listAllDestinations(signal), []);
  return (
    <label className="flex flex-col gap-1">
      <span className="font-semibold">{required ? t('কোথায় গিয়েছিলেন?', 'Where did you go?') : t('কোথায় গিয়েছিলেন? (ঐচ্ছিক)', 'Where did you go? (optional)')}</span>
      <select className={field} value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={invalid}>
        <option value="">{t('বেছে নিন', 'Choose')}</option>
        {data?.map((d) => <option key={d.id} value={d.id}>{pick(language, d.name_bn, d.name_en)}</option>)}
      </select>
      {Boolean(error) && <button type="button" className="underline self-start min-h-11 text-sm" onClick={reload}>{t('তালিকা আনা যায়নি। আবার চেষ্টা করুন।', 'The list could not load. Try again.')}</button>}
    </label>
  );
};

/** Nothing is shown for a destination without listed places: the question is optional and never blocks sharing. */
export const PlacesVisited: React.FC<{ destinationIds: string[]; chosen: string[]; onChange: (ids: string[]) => void }> = ({ destinationIds, chosen, onChange }) => {
  const { t, language } = useLanguage();
  const key = destinationIds.join(',');
  const { data } = useApiResource(async (signal) => (await Promise.all((key ? key.split(',') : []).map((id) => loadPlaces(id, signal)))).flatMap((loaded) => loaded.data.items), [key]);
  if (!key || !data?.length) return null;
  return (
    <fieldset className="flex flex-col gap-1">
      <legend className="font-semibold">{t('কোন জায়গাগুলোতে গিয়েছিলেন? (ঐচ্ছিক)', 'Which places did you visit? (optional)')}</legend>
      <div className="grid sm:grid-cols-2 gap-x-4">
        {data.map((place) => (
          <label key={place.id} className="flex items-center gap-2 min-h-11">
            <input type="checkbox" className="size-5" checked={chosen.includes(place.id)} onChange={(e) => onChange(e.target.checked ? [...chosen, place.id] : chosen.filter((id) => id !== place.id))} />
            {pick(language, place.name_bn, place.name_en)}
          </label>
        ))}
      </div>
    </fieldset>
  );
};
