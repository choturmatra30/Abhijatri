import React from 'react';
import { Link } from 'react-router-dom';
import { Bed, Compass, Landmark, Utensils } from 'lucide-react';
import { ApiError } from '../../api/client';
import { useLanguage } from '../../context/LanguageContext';
import { useApiResource } from '../../hooks/useApiResource';
import { useBrokenImage } from '../../hooks/useBrokenImage';
import { PLACES_NOT_IN_PACK, loadPlaces } from '../../offline/placesSource';
import type { PlaceCard as PlaceCardData } from '../../types/places';
import { formatNumber, pick, pickLang } from '../../utils/format';
import { ErrorState } from '../common/StatusViews';
import { PLACE_TYPE, needsRecheck } from './placeText';

/** Said in the guide and on the place page when a pack from before #266 is all this device has. */
export const NotInPackNote: React.FC = () => {
  const { t } = useLanguage();
  return (
    <p role="note" className="rounded-lg bg-muted p-3 text-sm text-foreground">
      {t(
        'এই ডিভাইসের অফলাইন প্যাকে জায়গা ও থাকা-খাওয়ার তথ্য এখনও নেই। অনলাইনে এসে প্যাকটি হালনাগাদ করুন।',
        'The offline pack on this device does not have places and stays yet. Go online and update the pack.',
      )}
    </p>
  );
};

/**
 * The places of a destination as cards that open their own page (#266 scope 5). Loaded on its own after the guide, so
 * the guide's first view stays as fast as it was; the stays, food and activities load only on the place page.
 */
export const PlacesSection: React.FC<{ destinationId: string; className?: string }> = ({ destinationId, className = '' }) => {
  const { t } = useLanguage();
  const { data, error, loading, reload } = useApiResource((signal) => loadPlaces(destinationId, signal), [destinationId]);
  if (data?.data.items.length === 0) return null; // this destination has no place records yet: the guide says what it has
  return (
    <section id="places" aria-labelledby="place-cards-heading" className={`flex flex-col gap-4 scroll-mt-20 ${className}`}>
      <div className="flex flex-col gap-1">
        <h2 id="place-cards-heading" className="text-base font-bold font-title text-foreground">
          {t('জায়গা, থাকা ও খাওয়া', 'Places, stays and food')}
        </h2>
        <p className="text-xs text-muted-foreground">
          {t('একটি জায়গা খুললে কাছের থাকার জায়গা, খাবার ও করণীয় দেখা যায়।', 'Open a place to see where to stay, eat and what to do near it.')}
        </p>
      </div>
      {loading && <p role="status" className="text-sm text-muted-foreground">{t('জায়গা লোড হচ্ছে…', 'Loading places…')}</p>}
      {!loading && error !== null && (error instanceof ApiError && error.code === PLACES_NOT_IN_PACK ? <NotInPackNote /> : <ErrorState error={error} onRetry={reload} />)}
      {!loading && data && (
        <ul className="grid gap-4 sm:grid-cols-2">
          {data.data.items.map((place) => (
            <Card key={place.id} place={place} today={data.data.as_of} />
          ))}
        </ul>
      )}
    </section>
  );
};

const Card: React.FC<{ place: PlaceCardData; today: string }> = ({ place, today }) => {
  const { language, t } = useLanguage();
  // #299: a photo not saved with an offline pack shows the no-photo drawing instead of a broken image.
  const { broken, imgProps } = useBrokenImage(place.photo?.src);
  const counts = [
    { icon: Bed, count: place.stay_count, label: t('থাকা', 'Stay') },
    { icon: Utensils, count: place.eat_count, label: t('খাওয়া', 'Eat') },
    { icon: Compass, count: place.do_count, label: t('করণীয়', 'Do') },
  ].filter((item) => item.count > 0);
  return (
    <li className="group relative flex flex-col overflow-hidden rounded-lg border border-border bg-card focus-within:ring-2 focus-within:ring-ring">
      <div className="relative h-36 bg-muted">
        {place.photo && !broken ? (
          <img {...imgProps} src={place.photo.src} alt="" loading="lazy" decoding="async" className="h-full w-full object-cover" />
        ) : (
          <Landmark aria-hidden="true" size={56} strokeWidth={1.25} className="absolute inset-0 m-auto text-muted-foreground/40" />
        )}
        <span className="absolute left-2.5 top-2.5 rounded-md bg-black/60 px-2 py-0.5 text-[11px] font-semibold text-white">{t(...PLACE_TYPE[place.place_type])}</span>
      </div>
      <div className="flex flex-1 flex-col gap-1.5 p-3">
        <h3 className="text-sm font-bold font-title text-foreground">
          {/* The link covers the whole card, and its text is only the name. */}
          <Link
            to={`/destinations/${place.destination_id}/places/${place.slug}`}
            lang={pickLang(language, place.name_bn, place.name_en)}
            className="after:absolute after:inset-0 focus:outline-none group-hover:underline underline-offset-4"
          >
            {pick(language, place.name_bn, place.name_en)}
          </Link>
        </h3>
        <p lang={pickLang(language, place.summary_bn, place.summary_en)} className="line-clamp-2 text-xs leading-relaxed text-muted-foreground">
          {pick(language, place.summary_bn, place.summary_en)}
        </p>
        <p className="mt-auto flex flex-wrap gap-x-3 gap-y-1 pt-1 text-[11px] font-semibold text-foreground">
          {counts.map(({ icon: Icon, count, label }) => (
            <span key={label} className="inline-flex items-center gap-1">
              <Icon size={12} aria-hidden="true" />
              {label} {formatNumber(count, language)}
            </span>
          ))}
          {place.is_estimate && <span className="text-amber-800 dark:text-amber-300">{t('আনুমানিক', 'Estimate')}</span>}
          {needsRecheck(place.refresh_due_on, today) && <span className="text-amber-800 dark:text-amber-300">{t('সম্প্রতি যাচাই হয়নি', 'Not recently verified')}</span>}
        </p>
      </div>
    </li>
  );
};
