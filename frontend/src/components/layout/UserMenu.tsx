import React, { useId } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, UserRound } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useSession } from '../../context/SessionContext';
import { useRevealCard } from '../common/useRevealCard';
import { buttonVariants } from '@/components/ui/button';

/**
 * The user button after the theme switch, and the card it opens (owner, 30 Nov 2026): the name large,
 * then the account links (member) or the guest ID (guest). The card grows out of the button, then its
 * rows appear one after another; with reduced motion it simply appears. Signing in, out and "Exit" stay
 * in the sidebar.
 */
export const UserMenu: React.FC = () => {
  const { t } = useLanguage();
  const { session, isVerifiedMember, status } = useSession();
  const panelId = useId();

  const member = session.kind === 'member';
  // #293: while the sign-in check runs the card names nobody (the boot screen no longer hides it meanwhile).
  const checking = status === 'loading';
  const name = checking ? t('অ্যাকাউন্ট', 'Account') : session.displayName ?? t('অতিথি', 'Guest');
  const links: [string, string, string][] = member
    ? [
        ['/verify', ...(isVerifiedMember ? (['যাচাইয়ের অবস্থা', 'Verification status'] as const) : (['যাচাইকৃত সদস্য হোন', 'Become a Verified Member'] as const))],
        ['/account/reviews', 'আমার রিভিউ', 'My reviews'],
        ['/account/reports', 'আমার রিপোর্ট', 'My reports'],
        ['/account/appeals', 'আপিল', 'Appeals'],
        ['/account/notifications', 'বিজ্ঞপ্তি ও ইমেইল', 'Notifications and email'],
        ['/account/delete', 'অ্যাকাউন্ট মুছুন', 'Delete my account'],
      ]
    : [];
  // Who this is, under the name (owner, 30 Nov 2026): Guest, Member, or Member with the verified badge.
  const role = checking ? t('যাচাই হচ্ছে…', 'Checking…') : member ? t('সদস্য', 'Member') : t('অতিথি', 'Guest');
  const verified = member && isVerifiedMember;
  const unreachable = status === 'unreachable';

  const rows = 1 + (checking ? 0 : member ? links.length : session.guestTag ? 1 : 0);
  // Opens and closes like every reveal card (useRevealCard; owner, 30 Nov 2026).
  const card = useRevealCard(rows);
  const ROW = card.rowClass;
  const rowDelay = card.rowStyle;

  let row = 0;
  return (
    <div className="relative" ref={card.wrapper}>
      <button
        ref={card.trigger}
        type="button"
        onClick={card.toggle}
        aria-expanded={card.open}
        aria-controls={panelId}
        aria-label={t(`অ্যাকাউন্ট: ${name}`, `Account: ${name}`)}
        className={buttonVariants({ variant: 'secondary', size: 'icon' })}
      >
        <UserRound size={16} aria-hidden="true" />
      </button>

      {card.shown && (
        <div
          id={panelId}
          className={`absolute right-0 top-12 z-40 w-max min-w-60 max-w-[min(28rem,calc(100vw-2rem))] p-4 rounded-md border border-surface-muted bg-card text-card-foreground origin-top-right ${card.boxClass}`}
          style={card.boxStyle}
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

          {checking ? null : member ? (
            <ul className="mt-5 flex flex-col">
              {links.map(([to, bn, en]) => (
                <li key={to} className={ROW} style={rowDelay(row++)}>
                  <Link
                    to={to}
                    onClick={card.closeNow}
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
