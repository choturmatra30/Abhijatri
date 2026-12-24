import React from 'react';
import { LogIn, type LucideIcon } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { SignInLink } from './SignInLink';
import { buttonVariants } from '@/components/ui/button';

type Pair = readonly [bn: string, en: string];

/**
 * What a guest sees on a members-only page once the session has answered (#300): a page heading that says what the
 * page is for, one line on why to sign in, and the sign-in button (it returns here afterwards).
 *
 * The page heading matters beyond reading order: the boot screen lifts as soon as the page behind has drawn an `h1`
 * and nothing is still loading. A bare "Sign in" box had no heading, so a guest's sign-in link stayed behind the boot
 * screen until its 2.5 s limit. This shows only after the session check, so no account content is drawn first.
 */
export const SignInRequired: React.FC<{ title: Pair; message: Pair; icon?: LucideIcon }> = ({ title, message, icon: Icon = LogIn }) => {
  const { t } = useLanguage();
  return (
    <section className="max-w-xl py-6 flex flex-col gap-4">
      <Icon size={34} className="text-amber-700 dark:text-amber-300" aria-hidden="true" />
      <h1 className="text-2xl font-bold font-title text-on-surface dark:text-on-dark">{t(...title)}</h1>
      <p className="text-on-surface-variant dark:text-on-dark-muted">{t(...message)}</p>
      <SignInLink className={buttonVariants({ className: 'self-start' })}>
        <LogIn aria-hidden="true" />
        {t('সাইন ইন', 'Sign in')}
      </SignInLink>
    </section>
  );
};
