import React, { useEffect, useId, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { BadgeCheck, UserRound } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useSession } from '../../context/SessionContext';
import { buttonVariants } from '@/components/ui/button';

const delayStyle = (ms: number): React.CSSProperties => ({ animationDelay: `${ms}ms`, ['--tw-animation-delay' as string]: `${ms}ms` });

/** Opening: the box grows (200 ms), then one row every 60 ms. */
const OPEN_ROW = 'motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-top-1 fill-mode-both duration-200';
const OPEN_BOX = 'motion-safe:animate-in motion-safe:fade-in motion-safe:zoom-in-90 duration-200';
/** Closing reverses it: rows fade from the last one up, 45 ms apart (150 ms each), then the box shrinks (150 ms). */
const CLOSE_ROW = 'motion-safe:animate-out motion-safe:fade-out motion-safe:slide-out-to-top-1 fill-mode-forwards duration-150';
const CLOSE_BOX = 'motion-safe:animate-out motion-safe:fade-out motion-safe:zoom-out-90 fill-mode-forwards duration-150 pointer-events-none';
const closeBoxDelay = (rows: number) => (rows - 1) * 45 + 150;

const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/**
 * The user button after the theme switch, and the card it opens (owner, 30 Nov 2026): the name large,
 * then the account links (member) or the guest ID (guest). The card grows out of the button, then its
 * rows appear one after another; with reduced motion it simply appears. Signing in, out and "Exit" stay
 * in the sidebar.
 */
export const UserMenu: React.FC = () => {
  const { t } = useLanguage();
  const { session, isVerifiedMember, status } = useSession();
  // 'closing' plays the reverse animation, then unmounts the card.
  const [phase, setPhase] = useState<'closed' | 'open' | 'closing'>('closed');
  const open = phase === 'open';
  const wrapper = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const panelId = useId();
  const { pathname } = useLocation();

  const close = () => setPhase(prefersReducedMotion() ? 'closed' : 'closing');

  // A page change closes at once; an outside click, Escape (focus returns to the button) or the button
  // itself close with the reverse animation (owner, 30 Nov 2026).
  useEffect(() => setPhase('closed'), [pathname]);
  useEffect(() => {
    if (!open) return undefined;
    const outside = (event: MouseEvent) => {
      if (wrapper.current && !wrapper.current.contains(event.target as Node)) close();
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        close();
        button.current?.focus();
      }
    };
    document.addEventListener('mousedown', outside);
    document.addEventListener('keydown', escape);
    return () => {
      document.removeEventListener('mousedown', outside);
      document.removeEventListener('keydown', escape);
    };
  }, [open]);

  const member = session.kind === 'member';
  const name = session.displayName ?? t('অতিথি', 'Guest');
  const links: [string, string, string][] = member
    ? [
        ['/verify', ...(isVerifiedMember ? (['যাচাইয়ের অবস্থা', 'Verification status'] as const) : (['যাচাইকৃত সদস্য হোন', 'Become a Verified Member'] as const))],
        ['/account/reviews', 'আমার রিভিউ', 'My reviews'],
        ['/account/reports', 'আমার রিপোর্ট', 'My reports'],
        ['/account/appeals', 'আপিল', 'Appeals'],
        ['/account/notifications', 'বিজ্ঞপ্তি ও ইমেইল', 'Notifications and email'],
      ]
    : [];
  // Who this is, under the name (owner, 30 Nov 2026): Guest, Member, or Member with the verified badge.
  const role = member ? t('সদস্য', 'Member') : t('অতিথি', 'Guest');
  const verified = member && isVerifiedMember;
  const unreachable = status === 'unreachable';

  const rows = 1 + (member ? links.length : session.guestTag ? 1 : 0);
  useEffect(() => {
    if (phase !== 'closing') return undefined;
    const timer = window.setTimeout(() => setPhase('closed'), closeBoxDelay(rows) + 150);
    return () => window.clearTimeout(timer);
  }, [phase, rows]);

  const closing = phase === 'closing';
  const ROW = closing ? CLOSE_ROW : OPEN_ROW;
  const rowDelay = (index: number) => delayStyle(closing ? (rows - 1 - index) * 45 : 200 + index * 60);

  let row = 0;
  return (
    <div className="relative" ref={wrapper}>
      <button
        ref={button}
        type="button"
        onClick={() => (open ? close() : setPhase('open'))}
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={t(`অ্যাকাউন্ট: ${name}`, `Account: ${name}`)}
        className={buttonVariants({ variant: 'secondary', size: 'icon' })}
      >
        <UserRound size={16} aria-hidden="true" />
      </button>

      {phase !== 'closed' && (
        <div
          id={panelId}
          className={`absolute right-0 top-12 z-40 w-max min-w-60 max-w-[min(28rem,calc(100vw-2rem))] p-4 rounded-md border border-surface-muted bg-card text-card-foreground origin-top-right ${closing ? CLOSE_BOX : OPEN_BOX}`}
          style={closing ? delayStyle(closeBoxDelay(rows)) : undefined}
        >
          <div className={`flex items-center gap-3 ${ROW}`} style={rowDelay(row++)}>
            <span className="w-10 h-10 shrink-0 rounded-md bg-muted flex items-center justify-center text-foreground">
              <UserRound size={20} aria-hidden="true" />
            </span>
            <span className="flex flex-col min-w-0">
              <span className="text-lg font-bold font-title leading-tight wrap-break-word">{name}</span>
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                {role}
                {verified && (
                  <>
                    <BadgeCheck size={14} className="text-primary shrink-0" aria-hidden="true" />
                    <span className="sr-only">{t('যাচাইকৃত সদস্য', 'Verified Member')}</span>
                  </>
                )}
              </span>
              {unreachable && (
                <span className="text-xs text-muted-foreground">
                  {t('সংযোগ নেই: সাইন-ইন যাচাই করা যাচ্ছে না', 'No connection: sign-in cannot be checked')}
                </span>
              )}
            </span>
          </div>

          {member ? (
            <ul className="mt-5 flex flex-col">
              {links.map(([to, bn, en]) => (
                <li key={to} className={ROW} style={rowDelay(row++)}>
                  <Link
                    to={to}
                    onClick={() => setPhase('closed')}
                    className="flex items-center min-h-10 px-2 -mx-2 rounded text-sm text-foreground hover:bg-muted transition-colors"
                  >
                    {t(bn, en)}
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            session.guestTag && (
              <p className={`mt-5 text-sm text-muted-foreground ${ROW}`} style={rowDelay(row++)}>
                {t('অতিথি আইডি', 'Guest ID')}: <span className="font-en font-semibold text-foreground">{session.guestTag}</span>
              </p>
            )
          )}
        </div>
      )}
    </div>
  );
};
