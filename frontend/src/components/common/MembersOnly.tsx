import React from 'react';
import { Outlet } from 'react-router-dom';
import { LogIn, Shield } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useSession, type Session } from '../../context/SessionContext';
import { SignInLink } from './SignInLink';
import { buttonVariants } from '@/components/ui/button';

/**
 * What a members-only area does for this visitor (#292). Only a session the server has answered as a guest gets the
 * sign-in prompt; while it is still being asked (or cannot be asked) the page loads as before, so a member never
 * waits longer and an offline visit keeps its own message.
 */
export function membersOnlyAccess(session: Session, status: 'loading' | 'ready' | 'unreachable'): 'sign-in' | 'page' {
  return status === 'ready' && session.kind === 'guest' ? 'sign-in' : 'page';
}

/**
 * The Tours routes (#292). A guest used to wait for the whole Tours code and its access check (a 401) before seeing
 * how to get in: 9 s on Slow 3G. Now the sign-in prompt shows as soon as the session says guest; the page's code is
 * never needed for that. Members get the page and its access check (verified, adult, feature on) exactly as before:
 * this decides nothing the server does not decide again.
 */
export const ToursMembersOnly: React.FC = () => {
  const { t } = useLanguage();
  const { session, status } = useSession();
  if (membersOnlyAccess(session, status) === 'page') return <Outlet />;
  return (
    <div className="max-w-xl py-6 flex flex-col gap-4">
      <Shield size={34} aria-hidden="true" />
      <h1 className="text-2xl font-bold">{t('Tours শুধু যাচাইকৃত প্রাপ্তবয়স্ক সদস্যদের জন্য', 'Tours is for verified adult members')}</h1>
      <p>{t('ট্যুর তৈরি করতে ও যাচাইকৃত ভ্রমণসঙ্গী খুঁজতে সাইন ইন করুন।', 'Sign in to create tours and find verified travel companions.')}</p>
      <SignInLink className={buttonVariants({ className: 'self-start' })}>
        <LogIn aria-hidden="true" />
        {t('সাইন ইন', 'Sign in')}
      </SignInLink>
    </div>
  );
};
