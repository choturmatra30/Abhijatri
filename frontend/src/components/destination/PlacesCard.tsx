import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Bed, Landmark, Search, Utensils, type LucideIcon } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import type { GuideCategory, GuideItem } from '../../types';
import { filterGuideItems } from '../../utils/destinationSort';
import { formatNumber, pick, pickLang } from '../../utils/format';
import { ProvenanceNote } from './ProvenanceNote';
import { placeImage } from '../../data/placeImages';
import { useBrokenImage } from '../../hooks/useBrokenImage';

/** Entries that are places go into the slideshow; the practical ones are "Good to know". */
const SLIDE_CATEGORIES: GuideCategory[] = ['ATTRACTION', 'FOOD', 'ACCOMMODATION'];
const GOOD_TO_KNOW: GuideCategory[] = ['TRANSPORT', 'LOCAL_PRACTICE'];

const SLIDE: Record<string, { label: [string, string]; icon: LucideIcon; tint: string }> = {
  ATTRACTION: { label: ['দর্শনীয় স্থান', 'Place'], icon: Landmark, tint: '#3f6e2f' },
  FOOD: { label: ['খাবার', 'Food'], icon: Utensils, tint: '#7c5a36' },
  ACCOMMODATION: { label: ['থাকার জায়গা', 'Stay'], icon: Bed, tint: '#2f5a8c' },
};
const CATEGORY_NAME: Record<GuideCategory, [string, string]> = {
  ATTRACTION: ['দর্শনীয় স্থান', 'Place'],
  FOOD: ['খাবার', 'Food'],
  ACCOMMODATION: ['থাকার জায়গা', 'Stay'],
  TRANSPORT: ['যাতায়াত', 'Getting there'],
  LOCAL_PRACTICE: ['স্থানীয় রীতি', 'Local practice'],
};

/** Seconds each slide takes to pass in the slideshow. */
const SECONDS_PER_SLIDE = 5;

/**
 * "Places to see" (owner, 1 Dec 2026), replacing the Travel guide section. A slideshow of the places,
 * food and stays from the destination's guide, in the content team's order (entries have no ratings
 * yet, so nothing is called "top rated"). Slides are not links: category top left, name bottom left,
 * the entry's photo over the whole slide when it has one (lazy-loaded; licensed Wikimedia Commons photos,
 * credited in the page's photo credits and cached for offline use), otherwise a calm category
 * colour with its icon, and a shadow rising from the bottom. The row glides by itself only when it
 * is wider than the card; it keeps gliding under the pointer, can be dragged or swiped, pauses under
 * keyboard focus, and stands still with reduced motion (Slideshow).
 *
 * The search at the top right finds any guide entry, places or practical ones, and lists the matches
 * with their full text and source under the slideshow. "Getting there" and local practices are listed
 * in "Good to know" in the same card. Everything works on the device, so also offline.
 */
export const PlacesCard: React.FC<{ items: GuideItem[]; className?: string }> = ({ items, className = '' }) => {
  const { language, t } = useLanguage();
  const [query, setQuery] = useState('');
  const slides = items.filter((item) => SLIDE_CATEGORIES.includes(item.category));
  const practical = items.filter((item) => GOOD_TO_KNOW.includes(item.category));
  const found = useMemo(() => (query.trim() ? filterGuideItems(items, 'ALL', query) : []), [items, query]);

  if (items.length === 0) return null;

  return (
    <section aria-labelledby="places-heading" className={`flex flex-col gap-4 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="places-heading" className="text-base font-bold font-title text-foreground">
          {t('যা দেখবেন', 'Places to see')}
        </h2>
        <label className="relative w-full sm:w-72">
          <span className="sr-only">{t('গাইডে খুঁজুন', 'Search the guide')}</span>
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" size={15} aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t('জায়গা, খাবার বা শব্দ খুঁজুন', 'Search places, food or any word')}
            className="w-full pl-9 pr-3 min-h-10 rounded-md border border-border bg-card text-sm text-foreground placeholder:text-muted-foreground"
          />
        </label>
      </div>

      {slides.length > 0 && <Slideshow slides={slides} />}

      {query.trim() && (
        <div className="flex flex-col gap-3 border-t border-border pt-4">
          <p role="status" className="text-xs font-semibold text-muted-foreground">
            {found.length === 0
              ? t('গাইডে কিছু মেলেনি; বাংলা ও ইংরেজি দুই ভাষাতেই খোঁজা যায়।', 'Nothing in the guide matches; Bangla and English both work.')
              : t(`${formatNumber(found.length, language)}টি মিল`, `${found.length} match${found.length === 1 ? '' : 'es'}`)}
          </p>
          {found.map((item) => (
            <Entry key={item.id} item={item} showCategory />
          ))}
        </div>
      )}

      {practical.length > 0 && (
        <div className="flex flex-col gap-3 border-t border-border pt-4">
          <h3 className="text-sm font-bold font-title text-foreground">{t('জেনে রাখুন', 'Good to know')}</h3>
          <div className="grid gap-x-8 gap-y-4 md:grid-cols-2">
            {/* Bold titles only: a category line here repeated the title ("Getting there"; owner, 1 Dec 2026). */}
            {practical.map((item) => (
              <Entry key={item.id} item={item} />
            ))}
          </div>
        </div>
      )}
    </section>
  );
};

/**
 * One guide entry in full: title, text and where it comes from. Search results add the category, except
 * when it would only repeat the title.
 */
const Entry: React.FC<{ item: GuideItem; showCategory?: boolean }> = ({ item, showCategory }) => {
  const { language, t } = useLanguage();
  const title = pick(language, item.title_bn, item.title_en);
  const category = t(...CATEGORY_NAME[item.category]);
  return (
    <article className="flex flex-col gap-1">
      {showCategory && category.toLocaleLowerCase() !== title.toLocaleLowerCase() && (
        <span className="text-[11px] font-semibold text-muted-foreground">{category}</span>
      )}
      <h4 lang={pickLang(language, item.title_bn, item.title_en)} className="text-sm font-bold font-title text-foreground">{title}</h4>
      <p lang={pickLang(language, item.body_bn, item.body_en)} className="text-sm font-body leading-relaxed text-muted-foreground">{pick(language, item.body_bn, item.body_en)}</p>
      <ProvenanceNote provenance={item.provenance} />
    </article>
  );
};

/** After the reader drags or swipes the row, it waits this long before gliding on. */
const RESUME_AFTER_MS = 1500;

/**
 * The row is a sideways-scrolling strip that the page moves itself (owner, 1 Dec 2026: it keeps gliding
 * under the pointer, and the reader can drag it with the mouse or swipe it by touch). Two copies of the
 * slides make the loop seamless: whenever the position passes one copy's width it jumps back by that width,
 * which looks the same. Keyboard focus pauses it (WCAG 2.2.2) and the arrow keys scroll it; with reduced
 * motion it never glides.
 */
const Slideshow: React.FC<{ slides: GuideItem[] }> = ({ slides }) => {
  const { t } = useLanguage();
  const frame = useRef<HTMLDivElement>(null);
  const row = useRef<HTMLUListElement>(null);
  const [moving, setMoving] = useState(false);

  // Glide only when the slides do not all fit.
  useEffect(() => {
    const measure = () => {
      if (frame.current && row.current) setMoving(row.current.scrollWidth > frame.current.clientWidth + 1);
    };
    measure();
    const observer = new ResizeObserver(measure);
    if (frame.current) observer.observe(frame.current);
    return () => observer.disconnect();
  }, [slides.length]);

  useEffect(() => {
    const el = frame.current;
    if (!moving || !el) return undefined;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const loopWidth = () => row.current?.offsetWidth ?? 0;

    let pos = el.scrollLeft; // kept as a float: the browser may round scrollLeft
    let written = el.scrollLeft;
    let holdUntil = 0;
    let touching = false;
    let drag: { x: number; left: number; id: number } | null = null;
    let last = performance.now();
    let frameId = 0;

    const wrap = (value: number, half: number) => (value >= half ? value - half : value < 0 ? value + half : value);

    const tick = (now: number) => {
      const seconds = Math.min(now - last, 100) / 1000;
      last = now;
      const half = loopWidth();
      if (half > 0 && !drag) {
        // The reader moved it (swipe, trackpad, keys, scrollbar): follow, and wait before gliding on.
        if (Math.abs(el.scrollLeft - written) > 1) {
          pos = el.scrollLeft;
          holdUntil = now + RESUME_AFTER_MS;
        }
        const held = reduced || touching || now < holdUntil || el.matches(':focus-visible');
        if (!held) pos += (half / (slides.length * SECONDS_PER_SLIDE)) * seconds;
        // At the very start there is nothing to the left: jump to the same view one copy further on.
        const next = held && pos < 1 && !touching ? pos + half : wrap(pos, half);
        if (!held || next !== pos) {
          pos = next;
          el.scrollLeft = pos;
        }
        written = el.scrollLeft;
      }
      frameId = requestAnimationFrame(tick);
    };
    frameId = requestAnimationFrame(tick);

    // Mouse drag (touch uses the browser's own swipe).
    const onDown = (event: PointerEvent) => {
      if (event.pointerType !== 'mouse' || event.button !== 0) return;
      drag = { x: event.clientX, left: el.scrollLeft, id: event.pointerId };
      el.setPointerCapture(event.pointerId);
      el.dataset.dragging = '';
    };
    const onMove = (event: PointerEvent) => {
      if (!drag || event.pointerId !== drag.id) return;
      const half = loopWidth();
      let target = drag.left - (event.clientX - drag.x);
      if (half > 0 && (target < 0 || target >= half)) {
        const shift = target < 0 ? half : -half;
        drag.left += shift;
        target += shift;
      }
      el.scrollLeft = target;
      pos = target;
      written = el.scrollLeft;
    };
    const onUp = (event: PointerEvent) => {
      if (!drag || event.pointerId !== drag.id) return;
      drag = null;
      holdUntil = performance.now() + RESUME_AFTER_MS;
      delete el.dataset.dragging;
    };
    const onTouchStart = () => {
      touching = true;
    };
    const onTouchEnd = () => {
      touching = false;
      holdUntil = performance.now() + RESUME_AFTER_MS;
    };

    el.addEventListener('pointerdown', onDown);
    el.addEventListener('pointermove', onMove);
    el.addEventListener('pointerup', onUp);
    el.addEventListener('pointercancel', onUp);
    el.addEventListener('touchstart', onTouchStart, { passive: true });
    el.addEventListener('touchend', onTouchEnd, { passive: true });
    el.addEventListener('touchcancel', onTouchEnd, { passive: true });
    return () => {
      cancelAnimationFrame(frameId);
      el.removeEventListener('pointerdown', onDown);
      el.removeEventListener('pointermove', onMove);
      el.removeEventListener('pointerup', onUp);
      el.removeEventListener('pointercancel', onUp);
      el.removeEventListener('touchstart', onTouchStart);
      el.removeEventListener('touchend', onTouchEnd);
      el.removeEventListener('touchcancel', onTouchEnd);
    };
  }, [moving, slides.length]);

  const list = (copy: boolean) => (
    <ul ref={copy ? undefined : row} aria-hidden={copy || undefined} className="flex shrink-0 gap-3 pr-3">
      {slides.map((item) => (
        <Slide key={item.id} item={item} />
      ))}
    </ul>
  );

  return (
    <div
      ref={frame}
      role="group"
      aria-roledescription={t('স্লাইড শো', 'slideshow')}
      aria-label={t('যা দেখবেন', 'Places to see')}
      className={`places-frame overflow-x-auto ${moving ? 'places-moving' : ''}`}
      tabIndex={moving ? 0 : undefined}
    >
      <div className="flex w-max">
        {list(false)}
        {/* A second copy makes the loop seamless; screen readers read the slides once. */}
        {moving && list(true)}
      </div>
    </div>
  );
};

const Slide: React.FC<{ item: GuideItem }> = ({ item }) => {
  const { language, t } = useLanguage();
  const look = SLIDE[item.category] ?? SLIDE.ATTRACTION;
  const Icon = look.icon;
  const name = pick(language, item.title_bn, item.title_en);
  // A licensed, self-hosted photo first (data/placeImages.ts, credited under the page), then one the API sends.
  const photo = placeImage(item.title_en)?.src ?? item.image_url ?? null;
  // #299: a photo not saved with an offline pack falls back to the category drawing, not a broken image.
  const { broken, imgProps } = useBrokenImage(photo);
  return (
    <li
      className="relative w-56 h-40 shrink-0 overflow-hidden rounded-lg shadow-[0_6px_16px_rgb(0_0_0/0.12)] select-none"
      style={{ backgroundColor: look.tint }}
    >
      {photo && !broken ? (
        // The name is printed on the slide, so the photo itself is decorative (alt="").
        <img {...imgProps} src={photo} alt="" loading="lazy" decoding="async" draggable={false} className="absolute inset-0 h-full w-full object-cover" />
      ) : (
        <Icon aria-hidden="true" size={84} strokeWidth={1.25} className="absolute -right-3 -top-2 text-white/15" />
      )}
      {/* The shadow rising from the bottom keeps the name readable on any photo. */}
      <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-3/4 bg-linear-to-t from-black/70 via-black/30 to-transparent" />
      <span className="absolute top-2.5 left-2.5 rounded-md bg-black/45 px-2 py-0.5 text-[11px] font-semibold text-white">
        {t(...look.label)}
      </span>
      <span lang={pickLang(language, item.title_bn, item.title_en)} className="absolute bottom-2.5 left-3 right-3 text-sm font-bold font-title leading-snug text-white line-clamp-2">{name}</span>
    </li>
  );
};
