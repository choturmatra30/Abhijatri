import React from 'react';
import { useLanguage } from '../context/LanguageContext';

/**
 * The privacy notice. It opens inside the app shell, with the sidebar and header, so a reader can go
 * back to the app from it (owner, 30 Nov 2026); it used to have a separate public page without them.
 */
export const PrivacyPage: React.FC = () => {
  const { t } = useLanguage();
  return (
    <div className="max-w-2xl flex flex-col gap-4 pb-12">
      <h1 className="text-2xl sm:text-3xl font-bold font-title text-foreground tracking-tight">{t('গোপনীয়তা', 'Privacy')}</h1>
      <p className="text-sm sm:text-base leading-relaxed text-foreground">
        {t(
          'অভিযাত্রী শুধু নিবন্ধনের সময় দেওয়া ইমেইল ও নাম রাখে; ইমেইল কেবল অ্যাকাউন্টের বার্তার (যাচাই, পাসওয়ার্ড রিসেট) জন্য ব্যবহৃত হয়। তথ্য বিক্রি বা শেয়ার করা হয় না।',
          'Abhijatri stores only the email address and name you give when you register, and uses the email only for account messages (verification and password reset). We do not sell or share your data.',
        )}
      </p>
    </div>
  );
};
