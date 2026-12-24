import React from 'react';
import { useLanguage } from '../../context/LanguageContext';
import { useApiResource } from '../../hooks/useApiResource';
import { loadPlaces } from '../../offline/placesSource';
import { pick } from '../../utils/format';

/**
 * "Which place is this about?" on the review forms (#268). Optional: no choice means the whole destination.
 * The list is the destination's published places, online or from the offline pack. A destination without
 * places, or a list that cannot load, leaves the question out; a review never waits for it.
 */
export const PlacePicker: React.FC<{
  id: string;
  destinationId: string;
  /** null = the whole destination; undefined = not touched (a guest's edit, where the current choice is unknown). */
  value: string | null | undefined;
  onChange: (placeId: string | null | undefined) => void;
  /** Offer "keep it as it is" for a form that cannot show the current choice. */
  allowKeep?: boolean;
  error?: string;
  labelClass: string;
  inputClass: string;
}> = ({ id, destinationId, value, onChange, allowKeep = false, error, labelClass, inputClass }) => {
  const { language, t } = useLanguage();
  const { data } = useApiResource((signal) => (destinationId ? loadPlaces(destinationId, signal) : Promise.resolve(null)), [destinationId]);
  const places = data && data.data.destination_id === destinationId ? data.data.items : [];
  // A place chosen before (a draft, or an earlier version) that is no longer listed stays visible, so it can be cleared.
  const unlisted = typeof value === 'string' && !places.some((place) => place.id === value);
  if (places.length === 0 && !unlisted && !error) return null;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className={labelClass}>
        {t('কোন জায়গা নিয়ে লিখছেন? (ঐচ্ছিক)', 'Which place is this about? (optional)')}
      </label>
      <select
        id={id}
        value={value === undefined ? 'keep' : (value ?? '')}
        onChange={(e) => onChange(e.target.value === 'keep' ? undefined : e.target.value || null)}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
        className={inputClass}
      >
        {allowKeep && <option value="keep">{t('আগের মতোই থাকুক', 'Keep it as it is')}</option>}
        <option value="">{t('পুরো গন্তব্য', 'The whole destination')}</option>
        {places.map((place) => (
          <option key={place.id} value={place.id}>
            {pick(language, place.name_bn, place.name_en)}
          </option>
        ))}
        {unlisted && <option value={value}>{t('আগে বাছাই করা জায়গা', 'The place chosen before')}</option>}
      </select>
      {error && (
        <p id={`${id}-error`} className="text-xs text-error-alert dark:text-red-400">
          {error}
        </p>
      )}
    </div>
  );
};
