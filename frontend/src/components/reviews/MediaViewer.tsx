import React, { useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog';
import { useLanguage } from '../../context/LanguageContext';
import type { PublicMedia } from '../../types';
import { formatNumber } from '../../utils/format';
import { ReportReview } from './ReportReview';

export type ViewableMedia = PublicMedia & { review_id: string };

/** The item after a move: stops at both ends, so the counter never jumps. Pure, for tests. */
export const step = (index: number, by: -1 | 1, count: number): number => Math.min(Math.max(index + by, 0), count - 1);

/** A sideways swipe of at least 48 px that is more sideways than vertical. Pure, for tests. */
export function swipeStep(dx: number, dy: number): -1 | 0 | 1 {
  if (Math.abs(dx) < 48 || Math.abs(dx) <= Math.abs(dy)) return 0;
  return dx < 0 ? 1 : -1;
}

/**
 * Full-screen viewer for approved photos and videos (#268): arrow keys, the two buttons or a swipe move between
 * items; Escape, the close button or a tap beside the picture closes it. A video has controls and never starts
 * by itself. The report button goes through the review's own report flow and names this photo or video.
 */
export const MediaViewer: React.FC<{ items: ViewableMedia[]; index: number | null; onIndex: (index: number | null) => void }> = ({ items, index, onIndex }) => {
  const { language, t } = useLanguage();
  const touch = useRef<{ x: number; y: number } | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const item = index === null ? undefined : items[index];
  const open = item !== undefined;

  useEffect(() => {
    if (index === null) return undefined;
    const onKey = (event: KeyboardEvent) => {
      // Inside a field or a playing video the arrow keys belong to that control.
      if ((event.target as HTMLElement | null)?.closest?.('input, textarea, select, video')) return;
      const by = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
      if (by === 0) return;
      event.preventDefault();
      onIndex(step(index, by, items.length));
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [index, items.length, onIndex]);

  if (!open || index === null) return null;
  const arrow = 'absolute top-1/2 -translate-y-1/2 inline-flex h-11 w-11 items-center justify-center rounded-full bg-black/60 text-white hover:bg-black/80 disabled:opacity-30';
  return (
    <Dialog open onOpenChange={(next) => !next && onIndex(null)}>
      <DialogContent size="full" className="gap-3 p-3 sm:p-4">
        <DialogTitle className="pr-10 text-sm">
          {item.kind === 'image' ? t('ছবি', 'Photo') : t('ভিডিও', 'Video')}{' '}
          <span aria-live="polite">{formatNumber(index + 1, language)} / {formatNumber(items.length, language)}</span>
        </DialogTitle>
        <div
          className="relative flex min-h-40 items-center justify-center touch-pan-y"
          onTouchStart={(event) => {
            const start = event.touches.length === 1 ? event.touches[0] : null;
            touch.current = start ? { x: start.clientX, y: start.clientY } : null;
          }}
          onTouchEnd={(event) => {
            const start = touch.current;
            const end = event.changedTouches[0];
            touch.current = null;
            if (!start || !end) return;
            const by = swipeStep(end.clientX - start.x, end.clientY - start.y);
            if (by !== 0) onIndex(step(index, by, items.length));
          }}
        >
          {failed === item.id ? (
            <p role="alert" className="p-6 text-sm">
              {t('ফাইলটি খোলা যায়নি। পৃষ্ঠাটি আবার লোড করুন।', 'This file could not be opened. Reload the page.')}
            </p>
          ) : item.kind === 'image' ? (
            <img key={item.id} src={item.url} alt={item.alt_text} onError={() => setFailed(item.id)} className="max-h-[72dvh] w-auto max-w-full object-contain" />
          ) : (
            <video key={item.id} src={item.url} controls preload="metadata" playsInline aria-label={item.alt_text} onError={() => setFailed(item.id)} className="max-h-[72dvh] w-full bg-black" />
          )}
          {items.length > 1 && (
            <>
              <button type="button" onClick={() => onIndex(step(index, -1, items.length))} disabled={index === 0} aria-label={t('আগেরটি', 'Previous')} className={`${arrow} left-1`}>
                <ChevronLeft size={22} aria-hidden="true" />
              </button>
              <button type="button" onClick={() => onIndex(step(index, 1, items.length))} disabled={index === items.length - 1} aria-label={t('পরেরটি', 'Next')} className={`${arrow} right-1`}>
                <ChevronRight size={22} aria-hidden="true" />
              </button>
            </>
          )}
        </div>
        <DialogDescription>{item.caption || item.alt_text}</DialogDescription>
        <ReportReview key={item.id} reviewId={item.review_id} media={item} />
      </DialogContent>
    </Dialog>
  );
};
