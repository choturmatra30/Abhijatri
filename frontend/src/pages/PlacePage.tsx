import React, { useRef, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ChevronRight, Clock, ExternalLink, Landmark, Ticket } from 'lucide-react';
import { ApiError } from '../api/client';
import { EmptyState, ErrorState } from '../components/common/StatusViews';
import { WhenNear } from '../components/common/WhenNear';
import { DestinationMap, type MapPoint } from '../components/destination/DestinationMap';
import { FactNote } from '../components/places/FactNote';
import { ListingCard } from '../components/places/ListingCard';
import { NotInPackNote } from '../components/places/PlacesSection';
import { ReportWrongInfo } from '../components/places/ReportWrongInfo';
import { PLACE_TYPE, feeText, licenceUrl } from '../components/places/placeText';
import { useLanguage } from '../context/LanguageContext';
import { useApiResource } from '../hooks/useApiResource';
import { useBrokenImage } from '../hooks/useBrokenImage';
import { openStreetMapUrl } from '../lib/mapTiles';
import { PLACES_NOT_IN_PACK, loadPlace } from '../offline/placesSource';
import type { ListingKind, PlaceDetail } from '../types/places';
import { formatNumber, pick, pickLang } from '../utils/format';
import { usePageTitle } from '../utils/pageTitle';

const loadPlaceReviews = () => import('../components/places/PlaceReviews').then((m) => m.PlaceReviews);

const CARD = 'tonal-card [--card-radius:0.75rem] shadow-[0_6px_20px_rgb(0_0_0/0.08)] dark:shadow-[0_6px_20px_rgb(0_0_0/0.45)]';

/**
 * One place inside a destination (#266): its photo, summary, fee and hours, map point, and Stay / Eat / Do.
 * The address `/destinations/{id}/places/{slug}` is permanent, so it can be shared and reviews can link to it.
 */
export const PlacePage: React.FC = () => {
  const { id = '', slug = '' } = useParams<{ id: string; slug: string }>();
  const { language, t } = useLanguage();
  const { data, error, loading, reload } = useApiResource((signal) => loadPlace(id, slug, signal), [id, slug]);
  const place = data?.data ?? null;
  usePageTitle(place ? pick(language, place.name_bn, place.name_en) : t('জায়গা', 'Place'), t);
  const missing = error instanceof ApiError && (error.code === 'NOT_FOUND' || error.code === 'VALIDATION_FAILED');

  return (
    <div className="flex flex-col gap-6 pb-12">
      <nav aria-label={t('আপনি এখানে', 'Breadcrumb')}>
        <ol className="flex flex-wrap items-center gap-x-1 text-xs font-semibold">
          <li>
            <Link to="/destinations" className="inline-flex min-h-11 items-center text-primary hover:underline underline-offset-4">
              {t('গন্তব্য', 'Destinations')}
            </Link>
          </li>
          <li className="inline-flex items-center gap-1">
            <ChevronRight size={14} aria-hidden="true" className="text-muted-foreground" />
            <Link to={`/destinations/${id}`} className="inline-flex min-h-11 items-center text-primary hover:underline underline-offset-4">
              {place ? pick(language, place.destination_name_bn, place.destination_name_en) : t('গাইড', 'Guide')}
            </Link>
          </li>
          {place && (
            <li className="inline-flex items-center gap-1">
              <ChevronRight size={14} aria-hidden="true" className="text-muted-foreground" />
              <span aria-current="page" className="text-foreground">
                {pick(language, place.name_bn, place.name_en)}
              </span>
            </li>
          )}
        </ol>
      </nav>

      {loading && <p role="status" className="text-sm text-muted-foreground">{t('জায়গা লোড হচ্ছে…', 'Loading the place…')}</p>}
      {!loading && error !== null &&
        (error instanceof ApiError && error.code === PLACES_NOT_IN_PACK ? (
          <NotInPackNote />
        ) : missing ? (
          <EmptyState title={t('জায়গাটি পাওয়া যায়নি', 'Place not found')} hint={t('লিংকটি পুরনো হতে পারে, অথবা জায়গাটি এখন প্রকাশিত নেই।', 'The link may be old, or the place is no longer published.')} />
        ) : (
          <ErrorState error={error} onRetry={reload} />
        ))}
      {!loading && place && (
        <>
          {data?.source === 'pack' && (
            <p role="note" className="rounded-lg bg-muted p-3 text-xs text-foreground">{t('সংরক্ষিত অফলাইন প্যাক থেকে দেখানো হচ্ছে।', 'Shown from the saved offline pack.')}</p>
          )}
          <PlaceView place={place} online={data?.source === 'network'} />
        </>
      )}
    </div>
  );
};

const PlaceView: React.FC<{ place: PlaceDetail; online: boolean }> = ({ place, online }) => {
  const { language, t } = useLanguage();
  const name = pick(language, place.name_bn, place.name_en);
  const today = place.as_of;
  const visit = place.visit_info;
  const fee = visit ? feeText(visit, language) : null;
  const hours = visit ? pick(language, visit.hours_bn, visit.hours_en) : '';
  const licence = place.photo ? licenceUrl(place.photo.licence) : null;
  // #299: offline without the saved photo, the same space shows a drawing (the credit stays: it names the photo).
  const { broken, imgProps } = useBrokenImage(place.photo?.src);
  const points: MapPoint[] = [
    { latitude: place.latitude, longitude: place.longitude, label: name, kind: 'destination' },
    ...[...place.stays, ...place.eats, ...place.activities].flatMap((item) =>
      item.latitude !== null && item.longitude !== null
        ? [{ latitude: item.latitude, longitude: item.longitude, label: pick(language, item.name_bn, item.name_en), kind: 'contact' as const }]
        : [],
    ),
  ];
  return (
    <div className="flex flex-col gap-6 lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start">
      <div className="flex min-w-0 flex-col gap-6">
        <article className={`${CARD} flex flex-col gap-4 overflow-hidden`}>
          {place.photo && (
            <figure>
              {broken ? (
                <div className="relative h-56 w-full bg-muted sm:h-80">
                  <Landmark aria-hidden="true" size={72} strokeWidth={1.25} className="absolute inset-0 m-auto text-muted-foreground/40" />
                </div>
              ) : (
                <img {...imgProps} src={place.photo.src} alt={pick(language, place.photo.alt_bn, place.photo.alt_en)} className="h-56 w-full object-cover sm:h-80" />
              )}
              <figcaption className="px-5 pt-2 text-[11px] text-muted-foreground sm:px-6">
                {t('ছবি', 'Photo')}:{' '}
                <a href={place.photo.source_url} target="_blank" rel="noopener noreferrer" className="underline underline-offset-2">{place.photo.credit}</a>
                {' · '}
                {licence ? (
                  <a href={licence} target="_blank" rel="noopener noreferrer license" lang="en" className="underline underline-offset-2">{place.photo.licence}</a>
                ) : (
                  place.photo.licence
                )}
                {' · '}
                {t('আকার পরিবর্তিত', 'resized')}
              </figcaption>
            </figure>
          )}
          <div className="flex flex-col gap-3 px-5 pb-5 sm:px-6 sm:pb-6">
            <div className="flex flex-wrap items-center gap-2">
              <h1 lang={pickLang(language, place.name_bn, place.name_en)} className="text-xl font-bold font-title text-foreground sm:text-2xl">{name}</h1>
              <span className="rounded-md bg-muted px-2 py-0.5 text-[11px] font-semibold">{t(...PLACE_TYPE[place.place_type])}</span>
            </div>
            <p lang={pickLang(language, place.summary_bn, place.summary_en)} className="text-sm leading-relaxed text-foreground">
              {pick(language, place.summary_bn, place.summary_en)}
            </p>
            <FactNote
              today={today}
              sourceRef={place.provenance.source_ref}
              publisher={place.provenance.publisher}
              licence={place.provenance.licence}
              verifiedOn={place.provenance.verified_on}
              refreshDueOn={place.refresh_due_on}
              isEstimate={place.is_estimate}
              beingChecked={place.being_checked}
            />
            {visit && (fee || hours) && (
              <div className="flex flex-col gap-2 border-t border-border pt-3">
                {fee && (
                  <p className="flex flex-wrap items-center gap-x-2 text-sm text-foreground">
                    <Ticket size={15} aria-hidden="true" className="text-primary" />
                    <span className="font-semibold">{t('প্রবেশমূল্য', 'Entry fee')}:</span> {pick(language, visit.fee_note_bn, visit.fee_note_en) || fee}
                  </p>
                )}
                {hours && (
                  <p className="flex flex-wrap items-center gap-x-2 text-sm text-foreground">
                    <Clock size={15} aria-hidden="true" className="text-primary" />
                    <span className="font-semibold">{t('খোলা থাকে', 'Open')}:</span> {hours}
                  </p>
                )}
                <FactNote today={today} sourceRef={visit.source_ref} verifiedOn={visit.verified_on} refreshDueOn={visit.refresh_due_on} isEstimate={visit.is_estimate} />
              </div>
            )}
            <ReportWrongInfo target="place" targetId={place.id} name={name} />
          </div>
        </article>
        <ListingTabs place={place} />
        {/* Below the first view: its code, its requests and every photo wait until the reader scrolls near it (#268 R4). */}
        {online ? (
          <WhenNear className="min-h-40" load={loadPlaceReviews} props={{ destinationId: place.destination_id, placeId: place.id, className: CARD }} />
        ) : (
          <p className="text-xs text-muted-foreground">
            {t('এই জায়গার রিভিউ ও ছবি সংযোগ ফিরলে দেখা যাবে।', 'Reviews and photos of this place show when you are back online.')}
          </p>
        )}
      </div>
      <section aria-labelledby="place-map-heading" className={`${CARD} flex flex-col gap-3 p-5`}>
        <h2 id="place-map-heading" className="text-sm font-bold font-title text-foreground">{t('মানচিত্র', 'Map')}</h2>
        <DestinationMap points={points} label={t(`${name}-এর মানচিত্র`, `Map of ${name}`)} />
        <a href={openStreetMapUrl(place.latitude, place.longitude)} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-1 self-start text-xs font-semibold text-primary underline underline-offset-2">
          {t('বড় মানচিত্রে খুলুন', 'Open larger map')}
          <ExternalLink size={11} aria-hidden="true" />
        </a>
      </section>
    </div>
  );
};

const TABS: { kind: ListingKind; bn: string; en: string; emptyBn: string; emptyEn: string }[] = [
  { kind: 'stay', bn: 'থাকা', en: 'Stay', emptyBn: 'এখানে এখনও কোনো যাচাই করা থাকার জায়গা নেই।', emptyEn: 'No checked place to stay here yet.' },
  { kind: 'eat', bn: 'খাওয়া', en: 'Eat', emptyBn: 'এখানে এখনও কোনো যাচাই করা খাবারের জায়গা নেই।', emptyEn: 'No checked place to eat here yet.' },
  { kind: 'do', bn: 'করণীয়', en: 'Do', emptyBn: 'এখানে এখনও কোনো যাচাই করা কাজ নেই।', emptyEn: 'No checked activity here yet.' },
];

/** Stay / Eat / Do as tabs (WAI-ARIA tabs: arrow keys move, one tab stop). The open tab is in the address (`?tab=eat`). */
const ListingTabs: React.FC<{ place: PlaceDetail }> = ({ place }) => {
  const { language, t } = useLanguage();
  const [params, setParams] = useSearchParams();
  const lists = { stay: place.stays, eat: place.eats, do: place.activities };
  const [first] = useState<ListingKind>(() => TABS.find((tab) => lists[tab.kind].length > 0)?.kind ?? 'stay');
  const asked = TABS.find((tab) => tab.kind === params.get('tab'))?.kind;
  const active = asked ?? first;
  const buttons = useRef<Partial<Record<ListingKind, HTMLButtonElement | null>>>({});
  const open = (kind: ListingKind) =>
    setParams((current) => { const next = new URLSearchParams(current); next.set('tab', kind); return next; }, { replace: true, preventScrollReset: true });
  const onKeyDown = (event: React.KeyboardEvent) => {
    const index = TABS.findIndex((tab) => tab.kind === active);
    const next = event.key === 'ArrowRight' ? index + 1 : event.key === 'ArrowLeft' ? index - 1 : event.key === 'Home' ? 0 : event.key === 'End' ? TABS.length - 1 : null;
    if (next === null) return;
    event.preventDefault();
    const kind = TABS[(next + TABS.length) % TABS.length].kind;
    open(kind);
    buttons.current[kind]?.focus();
  };
  return (
    <section aria-label={t('থাকা, খাওয়া ও করণীয়', 'Stay, eat and do')} className={`${CARD} flex flex-col gap-4 p-5 sm:p-6`}>
      <div role="tablist" aria-label={t('থাকা, খাওয়া ও করণীয়', 'Stay, eat and do')} onKeyDown={onKeyDown} className="flex gap-1 border-b border-border">
        {TABS.map((tab) => (
          <button
            key={tab.kind}
            ref={(element) => { buttons.current[tab.kind] = element; }}
            type="button"
            role="tab"
            id={`tab-${tab.kind}`}
            aria-selected={active === tab.kind}
            aria-controls={`panel-${tab.kind}`}
            tabIndex={active === tab.kind ? 0 : -1}
            onClick={() => open(tab.kind)}
            className={`min-h-11 flex-1 border-b-2 px-3 text-sm font-bold sm:flex-none sm:px-5 ${active === tab.kind ? 'border-primary text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground'}`}
          >
            {t(tab.bn, tab.en)} ({formatNumber(lists[tab.kind].length, language)})
          </button>
        ))}
      </div>
      {TABS.map((tab) => (
        <div key={tab.kind} role="tabpanel" id={`panel-${tab.kind}`} aria-labelledby={`tab-${tab.kind}`} hidden={active !== tab.kind} tabIndex={0}>
          {active === tab.kind &&
            (lists[tab.kind].length === 0 ? (
              <p className="text-sm text-muted-foreground">{t(tab.emptyBn, tab.emptyEn)}</p>
            ) : (
              <ul className="flex flex-col gap-3">
                {lists[tab.kind].map((listing) => (
                  <ListingCard key={listing.id} listing={listing} today={place.as_of} />
                ))}
              </ul>
            ))}
        </div>
      ))}
    </section>
  );
};
