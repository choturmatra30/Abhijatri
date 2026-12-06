import React from 'react';
import { NavLink } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { formatCalendarDate } from '../../utils/format';

/** Version date of the published Privacy Policy, Terms & Conditions, and Notice & Takedown pages (Security.md 3.4). */
export const LEGAL_VERSION = '2026-12-05';

export interface LegalSection {
  heading: [string, string];
  paragraphs: [string, string][];
  bullets?: [string, string][];
}

const LEGAL_PAGES: { to: string; label: [string, string] }[] = [
  { to: '/privacy', label: ['গোপনীয়তা', 'Privacy'] },
  { to: '/terms', label: ['শর্তাবলি', 'Terms'] },
  { to: '/takedown', label: ['অপসারণ নীতি', 'Takedown'] },
];

/**
 * Shared frame for versioned, equal-prominence Bangla/English policy pages (Security.md 3.4, 10.2).
 */
export const LegalDocument: React.FC<{
  title: [string, string];
  intro: [string, string];
  sections: LegalSection[];
  after?: React.ReactNode;
}> = ({ title, intro, sections, after }) => {
  const { language, t } = useLanguage();
  const effectiveDate = formatCalendarDate(LEGAL_VERSION, language);

  return (
    <div className="max-w-2xl flex flex-col gap-6 pb-12">
      <nav aria-label={t('আইনি ও নীতিমালা পাতা', 'Legal and policy pages')} className="flex flex-wrap gap-2">
        {LEGAL_PAGES.map((page) => (
          <NavLink
            key={page.to}
            to={page.to}
            className={({ isActive }) =>
              `inline-flex items-center min-h-11 px-3.5 rounded-md border text-xs font-semibold transition-colors ${
                isActive
                  ? 'bg-primary text-primary-foreground border-primary'
                  : 'bg-card text-foreground border-border hover:bg-muted'
              }`
            }
          >
            {t(...page.label)}
          </NavLink>
        ))}
      </nav>

      <header className="flex flex-col gap-2">
        <h1 className="text-2xl sm:text-3xl font-bold font-title text-foreground tracking-tight">{t(...title)}</h1>
        <p className="text-xs text-muted-foreground">
          {t(
            `সংস্করণ ${LEGAL_VERSION} · কার্যকর: ${effectiveDate}`,
            `Version ${LEGAL_VERSION} · Effective: ${effectiveDate}`,
          )}
        </p>
        <p className="text-sm sm:text-base leading-relaxed text-foreground mt-1">{t(...intro)}</p>
      </header>

      <div className="flex flex-col gap-6">
        {sections.map((section) => (
          <section key={section.heading[1]} className="flex flex-col gap-2.5">
            <h2 className="text-lg font-bold font-title text-foreground">{t(...section.heading)}</h2>
            {section.paragraphs.map((paragraph, index) => (
              <p key={index} className="text-sm sm:text-base leading-relaxed text-foreground">
                {t(...paragraph)}
              </p>
            ))}
            {section.bullets && section.bullets.length > 0 && (
              <ul className="list-disc pl-5 flex flex-col gap-1.5 text-sm leading-relaxed text-foreground">
                {section.bullets.map((bullet, index) => (
                  <li key={index}>{t(...bullet)}</li>
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>

      {after}
    </div>
  );
};
