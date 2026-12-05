import React from 'react';
import { Link } from 'react-router-dom';
import { LegalDocument, type LegalSection } from '../components/common/LegalDocument';
import { RemovalRequestForm } from '../components/reviews/RemovalRequestForm';
import { useLanguage } from '../context/LanguageContext';
import { buttonVariants } from '@/components/ui/button';

const SECTIONS: LegalSection[] = [
  {
    heading: ['১. প্রকাশিত রিভিউ সম্পর্কে অভিযোগ (রিপোর্ট)', '1. Reporting published content'],
    paragraphs: [
      [
        'যেকোনো প্রকাশিত রিভিউয়ে গোপনীয়তা লঙ্ঘন, হয়রানি, মিথ্যা বা অনিরাপদ তথ্য, স্প্যাম বা স্বার্থের সংঘাত থাকলে গন্তব্য পাতার ওই রিভিউ থেকেই সরাসরি রিপোর্ট করা যায়।',
        'If a published review contains private information, harassment, false or unsafe guidance, spam, or an undisclosed conflict of interest, anyone can report it directly from that review on the destination page.',
      ],
    ],
  },
  {
    heading: ['২. নিজের রিভিউ প্রত্যাহার বা অপসারণ', '2. Withdrawing or removing your own review'],
    paragraphs: [
      [
        'আপনার লেখা রিভিউ আপনি যেকোনো সময় সরিয়ে নিতে পারেন। প্রত্যাহার করা হলে রিভিউটি পাবলিক তালিকা ও রেটিং থেকে সরে যায়।',
        'You can remove your own review at any time. Once withdrawn, it is removed from the public feed and rating totals.',
      ],
    ],
    bullets: [
      [
        'সদস্য হলে "আমার রিভিউ" পাতা থেকে এক ক্লিকেই প্রত্যাহার করতে পারবেন।',
        'Signed-in Members can withdraw directly from My Reviews.',
      ],
      [
        'গেস্ট হিসেবে রিভিউ দিলে জমা দেওয়ার সময় পাওয়া রিসিপ্ট দিয়ে "রিসিপ্ট দিয়ে দেখুন" পাতা থেকে প্রত্যাহার করতে পারবেন।',
        'Guests who still have their submission receipt can check status or withdraw on Check with receipt.',
      ],
      [
        'গেস্ট রিসিপ্ট হারিয়ে গেলে নিচের "রিসিপ্ট হারিয়ে গেছে?" ফর্মের মাধ্যমে মডারেটরের কাছে অপসারণের অনুরোধ পাঠানো যাবে।',
        'If you lost your Guest receipt, use the "Lost your receipt?" request form below so a moderator can verify ownership and remove it.',
      ],
    ],
  },
  {
    heading: ['৩. মডারেশন পর্যালোচনা ও আপিল প্রক্রিয়া', '3. Moderation review and appeals'],
    paragraphs: [
      [
        'কোনো রিপোর্টের কারণে রিভিউ স্বয়ংক্রিয়ভাবে মুছে ফেলা হয় না; প্রতিটি অভিযোগ মানব মডারেটর পর্যালোচনা করে নির্দিষ্ট কারণসহ সিদ্ধান্ত নেন।',
        'No review is automatically deleted by a report alone; a human moderator reviews the case and records a decision reason in the audit log.',
      ],
    ],
    bullets: [
      [
        'গুরুতর গোপনীয়তা বা নিরাপত্তা-সংক্রান্ত অভিযোগে পর্যালোচনা চলাকালে রিভিউ সাময়িকভাবে লুকানো থাকতে পারে এবং সিদ্ধান্ত না হওয়া পর্যন্ত মূল রেটিংয়ে প্রভাব পড়ে না।',
        'For severe privacy or safety complaints, a review may be temporarily hidden while a moderator decides the report.',
      ],
      [
        'অজ্ঞাত রিপোর্ট বা অপসারণ অনুরোধে দেওয়া যোগাযোগের তথ্য মামলা বন্ধ হওয়ার ৩০ দিন পর মুছে ফেলা হয়।',
        'Optional contact details submitted with anonymous reports or removal requests are erased 30 days after the case is closed.',
      ],
      [
        'কোনো সিদ্ধান্তে আপত্তি থাকলে লেখক ৩০ দিনের মধ্যে আপিল করতে পারেন; মূল সিদ্ধান্তকারীর পরিবর্তে অন্য একজন মডারেটর আপিল পর্যালোচনা করেন।',
        'Authors may appeal a rejection or takedown within 30 days; appeals are reviewed by a different moderator from the original decision-maker.',
      ],
    ],
  },
];

const TakedownActions: React.FC = () => {
  const { t } = useLanguage();
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap gap-2">
        <Link to="/reviews/receipt" className={buttonVariants({ variant: 'outline', size: 'sm' })}>
          {t('রিসিপ্ট দিয়ে দেখুন', 'Check with receipt')}
        </Link>
        <Link to="/account/reviews" className={buttonVariants({ variant: 'outline', size: 'sm' })}>
          {t('আমার রিভিউ', 'My reviews')}
        </Link>
        <Link to="/account/appeals" className={buttonVariants({ variant: 'outline', size: 'sm' })}>
          {t('আমার আপিল', 'My appeals')}
        </Link>
      </div>
      <RemovalRequestForm />
    </div>
  );
};

/** Versioned bilingual Notice and Takedown page (Security.md 3.4, 10.2). */
export const TakedownPage: React.FC = () => (
  <LegalDocument
    title={['অভিযোগ ও অপসারণ নীতি', 'Notice and Takedown']}
    intro={[
      'অনুপযুক্ত বা ব্যক্তিগত তথ্যসমৃদ্ধ কনটেন্ট রিপোর্ট করা, নিজের রিভিউ প্রত্যাহার করা এবং রিসিপ্ট ছাড়া অপসারণের অনুরোধ জানানোর পদ্ধতি নিচে দেওয়া হলো।',
      'How to report policy-violating or private content, withdraw your own review, or request removal when you no longer have your Guest receipt.',
    ]}
    sections={SECTIONS}
    after={<TakedownActions />}
  />
);
