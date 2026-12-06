import React from 'react';
import { LegalDocument, type LegalSection } from '../components/common/LegalDocument';

const SECTIONS: LegalSection[] = [
  {
    heading: ['১. আমরা কী তথ্য সংগ্রহ করি', '1. Information we collect'],
    paragraphs: [
      [
        'সদস্য অ্যাকাউন্ট খুললে অভিযাত্রী আপনার দেওয়া নাম ও ইমেইল ঠিকানা সংরক্ষণ করে; ইমেইল কেবল অ্যাকাউন্ট যাচাই, পাসওয়ার্ড রিসেট এবং আপনার নির্বাচিত বিজ্ঞপ্তির জন্য ব্যবহৃত হয়।',
        'When you register a Member account, Abhijatri stores the display name and email address you provide; your email is used only for account verification, password resets, and notifications you enable.',
      ],
    ],
    bullets: [
      [
        'অতিথি (Guest) দর্শকের নাম কেবল আপনার ডিভাইসেই থাকে; সার্ভারে কোনো অতিথি প্রোফাইল তৈরি হয় না। অতিথি রিভিউতে ব্রাউজার থেকে তৈরি একটি বেনামী ট্যাগ দেখানো হয় যাতে একই ব্রাউজারের রিভিউ একত্রে বোঝা যায়।',
        'A Guest display name stays on your device only; no guest profile is created on the server. Published guest reviews show a browser-derived guest tag so readers can see they came from the same browser.',
      ],
      [
        'যাচাইকৃত সদস্য (১৮+ বছর) আবেদন করলে আইনি নাম, জন্মতারিখ, লিঙ্গ, নিজ জেলা, পেশা, যাচাইকৃত ফোন নম্বর, পরিচয়পত্রের ছবি ও লাইভ সেলফি কেবল অনুমোদিত মডারেটররা পর্যালোচনার জন্য দেখেন।',
        'If you apply for Verified Member status (18+), your legal name, date of birth, gender, home district, occupation, verified phone number, ID document photos, and live selfie are visible only to authorised moderators during review.',
      ],
      [
        'আমরা আপনার ব্যক্তিগত তথ্য বিক্রি করি না এবং বিজ্ঞাপন বা তৃতীয় পক্ষের আচরণগত ট্র্যাকিং ব্যবহার করি না।',
        'We never sell your personal information and do not use advertising or third-party behavioural tracking.',
      ],
    ],
  },
  {
    heading: ['২. কুকি, ডিভাইস সংরক্ষণ ও অপব্যবহার প্রতিরোধ', '2. Cookies, device storage, and anti-abuse'],
    paragraphs: [
      [
        'শুধু প্রয়োজনীয় কুকি ও স্থানীয় সংরক্ষণ ব্যবহার করা হয়; অফলাইন প্যাক ও খসড়া আপনার ডিভাইসে থাকে।',
        'Only strictly necessary cookies and local device storage are used; offline packs and unsent drafts remain under your control on your device.',
      ],
    ],
    bullets: [
      [
        'সদস্য ও স্টাফ সেশনে কেবল HttpOnly, Secure ও SameSite কুকি এবং CSRF সুরক্ষা ব্যবহৃত হয়।',
        'Member and staff sessions use HttpOnly, Secure, SameSite cookies protected by CSRF tokens.',
      ],
      [
        'গেস্ট রিভিউ ও অজ্ঞাত রিপোর্টে বট প্রতিরোধের জন্য Cloudflare Turnstile ব্যবহৃত হয়।',
        'Cloudflare Turnstile is used on Guest review and anonymous report forms to prevent automated abuse.',
      ],
      [
        'অফলাইনে লেখা রিভিউ খসড়া ও অপ্রেরিত খসড়ার রিসিপ্ট আপনার ডিভাইসের IndexedDB-তে সংরক্ষিত থাকে (ডিফল্টভাবে এনক্রিপ্ট করা নয়); আপনি যেকোনো সময় খসড়া মুছে ফেলতে পারেন।',
        'Review drafts and receipts for unsent drafts stored in IndexedDB are not encrypted by the browser by default; you can delete any draft at any time.',
      ],
      [
        'Upstash Redis কেবল দৈনিক ভিজিট ও সিস্টেম ইভেন্টের সমষ্টিগত সংখ্যা রাখে—কোনো নাম, অতিথি ট্যাগ, আইপি ঠিকানা বা ইউজার আইডি সেখানে থাকে না।',
        'Upstash Redis holds aggregate daily visit and system counters only—no names, guest tags, IP addresses, or user IDs are stored there.',
      ],
    ],
  },
  {
    heading: ['৩. তথ্য সংরক্ষণের সময়সীমা ও মুছে ফেলা', '3. Retention and deletion'],
    paragraphs: [
      [
        'তথ্য কেবল প্রয়োজনীয় সময় পর্যন্ত রাখা হয় এবং নির্দিষ্ট সময়সীমা শেষে স্বয়ংক্রিয় বা পর্যালোচনাভিত্তিকভাবে মুছে ফেলা হয়।',
        'Information is retained only as long as needed and removed according to fixed retention windows.',
      ],
    ],
    bullets: [
      [
        'প্রকাশিত রিভিউ: লেখক প্রত্যাহার না করা বা নীতিগত কারণে অপসারিত না হওয়া পর্যন্ত থাকে।',
        'Published reviews remain until withdrawn by the author or removed under moderation policy.',
      ],
      [
        'প্রত্যাখ্যাত রিভিউ: ৩০ দিনের আপিলের সুযোগ শেষ হলে শিরোনাম, লেখা ও মিডিয়া মুছে ফেলা হয়।',
        'Rejected review titles, text, and media are redacted once the 30-day appeal window closes.',
      ],
      [
        'পরিচয় যাচাইয়ের ছবি: অনুমোদনের ২৪ ঘণ্টা পর অথবা প্রত্যাখ্যানের ৩০ দিন পর পরিচয়পত্র ও সেলফির ছবি মুছে ফেলা হয়; নথির নম্বরের কেবল শেষ ৪টি অঙ্ক রাখা হয়।',
        'Verification evidence (document photos and selfie) is deleted 24 hours after approval or 30 days after rejection; only the last 4 digits of the document number are kept.',
      ],
      [
        'অজ্ঞাত রিপোর্টের যোগাযোগ ও রিট্রাই কী: রিপোর্ট বন্ধ হওয়ার ৩০ দিন পর যোগাযোগের তথ্য এবং ৭২ ঘণ্টা পর Idempotency কী মুছে ফেলা হয়।',
        'Optional contact details on anonymous reports are erased 30 days after closure, and Idempotency replay records expire after 72 hours.',
      ],
    ],
  },
  {
    heading: ['৪. আপনার নিয়ন্ত্রণ ও অধিকার', '4. Your controls'],
    paragraphs: [
      [
        'প্রকাশের আগে বা পরে আপনি আপনার রিভিউ পরিচালনা করতে পারেন, খসড়া বা অফলাইন প্যাক মুছতে পারেন এবং অপসারণ নীতি পাতা থেকে রিভিউ সরানোর অনুরোধ জানাতে পারেন।',
        'You can manage your reviews, delete locally saved drafts or offline packs at any time, and request removal through the Notice and Takedown page.',
      ],
    ],
  },
];

/** Versioned bilingual Privacy Policy (Security.md 3.4, 10.2). */
export const PrivacyPage: React.FC = () => (
  <LegalDocument
    title={['গোপনীয়তা নীতি', 'Privacy Policy']}
    intro={[
      'অভিযাত্রী কীভাবে আপনার তথ্য সংগ্রহ, ব্যবহার, সংরক্ষণ ও সুরক্ষিত রাখে তা এখানে স্পষ্টভাবে উল্লেখ করা হয়েছে।',
      'This notice explains clearly what information Abhijatri collects, how it is used, how long it is kept, and how you control it.',
    ]}
    sections={SECTIONS}
  />
);
