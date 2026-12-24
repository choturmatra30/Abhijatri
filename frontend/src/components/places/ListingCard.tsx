import React from 'react';
import { ExternalLink, MapPin, Phone } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { openStreetMapUrl } from '../../lib/mapTiles';
import type { Listing } from '../../types/places';
import { formatNumber, pick, pickLang } from '../../utils/format';
import { FactNote } from './FactNote';
import { ReportWrongInfo } from './ReportWrongInfo';
import { PRICE_BAND, facilityNames, priceText } from './placeText';

/** One stay, restaurant or activity. No rating is shown: there are none of our own yet (#266 out of scope). */
export const ListingCard: React.FC<{ listing: Listing; today: string }> = ({ listing, today }) => {
  const { language, t } = useLanguage();
  const name = pick(language, listing.name_bn, listing.name_en);
  const facilities = facilityNames(listing.facilities, language);
  const address = pick(language, listing.address_bn, listing.address_en);
  const link = 'inline-flex min-h-11 items-center gap-1 font-semibold text-primary underline underline-offset-2';
  return (
    <li className="flex flex-col gap-2 rounded-lg border border-border p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h3 lang={pickLang(language, listing.name_bn, listing.name_en)} className="text-sm font-bold font-title text-foreground">
          {name}
        </h3>
        {listing.price_band && <span className="rounded-md bg-muted px-2 py-0.5 text-[11px] font-semibold">{t(...PRICE_BAND[listing.price_band])}</span>}
      </div>
      <p lang={pickLang(language, listing.summary_bn, listing.summary_en)} className="text-sm leading-relaxed text-muted-foreground">
        {pick(language, listing.summary_bn, listing.summary_en)}
      </p>
      {listing.price ? (
        <div className="flex flex-col gap-1">
          <p className="text-sm font-semibold text-foreground">{priceText(listing.price, language)}</p>
          {(listing.price.source_ref !== listing.provenance.source_ref || listing.price.is_estimate !== listing.is_estimate) && (
            <div>
              <span className="sr-only">{t('দামের সূত্র', 'Source of the price')}: </span>
              <FactNote
                today={today}
                sourceRef={listing.price.source_ref}
                publisher={t('দাম', 'price')}
                verifiedOn={listing.price.verified_on}
                refreshDueOn={listing.price.refresh_due_on}
                isEstimate={listing.price.is_estimate}
              />
            </div>
          )}
        </div>
      ) : (
        <p className="text-xs text-muted-foreground">{t('দাম জানা নেই', 'Price not known')}</p>
      )}
      {facilities.length > 0 && <p className="text-xs text-muted-foreground">{facilities.join(' · ')}</p>}
      {(address || listing.distance_km !== null) && (
        <p className="text-xs text-muted-foreground">
          {address}
          {address && listing.distance_km !== null && ' · '}
          {listing.distance_km !== null &&
            t(`জায়গা থেকে সোজা পথে প্রায় ${formatNumber(listing.distance_km, 'bn', 1)} কিমি`, `About ${formatNumber(listing.distance_km, 'en', 1)} km from the place in a straight line`)}
        </p>
      )}
      {(listing.phone || listing.website || listing.latitude !== null) && (
        <div className="flex flex-wrap gap-x-4 text-xs">
          {listing.phone && (
            <a href={`tel:${listing.phone.replace(/[\s-]/g, '')}`} className={link}>
              <Phone size={13} aria-hidden="true" />
              <span lang="en">{listing.phone}</span>
            </a>
          )}
          {listing.website && (
            <a href={listing.website} target="_blank" rel="noopener noreferrer" className={link}>
              {t('ওয়েবসাইট', 'Website')}
              <ExternalLink size={11} aria-hidden="true" />
            </a>
          )}
          {listing.latitude !== null && listing.longitude !== null && (
            <a href={openStreetMapUrl(listing.latitude, listing.longitude)} target="_blank" rel="noopener noreferrer" className={link}>
              <MapPin size={13} aria-hidden="true" />
              {t('মানচিত্রে', 'On the map')}
            </a>
          )}
        </div>
      )}
      <FactNote
        today={today}
        sourceRef={listing.provenance.source_ref}
        publisher={listing.provenance.publisher}
        licence={listing.provenance.licence}
        verifiedOn={listing.provenance.verified_on}
        refreshDueOn={listing.refresh_due_on}
        isEstimate={listing.is_estimate}
        beingChecked={listing.being_checked}
      />
      <ReportWrongInfo target="listing" targetId={listing.id} name={name} />
    </li>
  );
};
