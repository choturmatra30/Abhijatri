import React from 'react';
import { LegalDocument, type LegalSection } from '../components/common/LegalDocument';

const SECTIONS: LegalSection[] = [
  {
    heading: ['১. গন্তব্য গাইড ও নিরাপত্তা সতর্কতার ব্যবহার', '1. Using destination guides and advisories'],
    paragraphs: [
      [
        'অভিযাত্রীর গন্তব্য তথ্য, যোগাযোগ নম্বর ও নিরাপত্তা সতর্কতা কেবল তথ্যমূলক সহায়তার জন্য। প্রতিটি তথ্যের সাথে উৎস ও সর্বশেষ যাচাইয়ের তারিখ দেখানো হয়।',
        'Destination guides, emergency contacts, and advisories on Abhijatri are informational aids. Every entry displays its source and last verification date.',
      ],
    ],
    bullets: [
      [
        'মেয়াদোত্তীর্ণ সতর্কতা কখনো বর্তমান তথ্য হিসেবে দেখানো হয় না; অফলাইন প্যাক মেয়াদ শেষ হলে সতর্কীকরণ দেখায়।',
        'Expired advisories are never presented as current guidance, and out-of-date offline packs carry visible expiry warnings.',
      ],
      [
        'যাত্রার আগে স্থানীয় আবহাওয়া, সড়ক পরিস্থিতি, অনুমতিপত্র ও প্রশাসনিক নির্দেশনা নিজ দায়িত্বে যাচাই করে নেবেন।',
        'You remain responsible for confirming local weather, road conditions, permits, and official instructions before travelling.',
      ],
    ],
  },
  {
    heading: ['২. রিভিউ, রেটিং ও অফলাইন প্যাক', '2. Reviews, ratings, and offline packs'],
    paragraphs: [
      [
        'সকল গেস্ট ও সদস্য রিভিউ প্রকাশের আগে মডারেশনের মধ্য দিয়ে যায়।',
        'All Guest and Member reviews pass moderation before publication.',
      ],
    ],
    bullets: [
      [
        'কমিউনিটি রেটিংয়ে কেবল যোগ্য যাচাইকৃত সদস্যদের রিভিউ গণনা হয়; অতিথি মতামত সবসময় আলাদা দেখানো হয়।',
        'Community Rating counts only eligible Verified Member reviews and is always kept separate from Guest Feedback.',
      ],
      [
        'আপনার প্রকাশিত রিভিউ নির্দিষ্ট সময়সীমার অফলাইন গন্তব্য প্যাকে অন্তর্ভুক্ত হতে পারে, যাতে ইন্টারনেট না থাকা অবস্থায়ও ভ্রমণকারীরা তা পড়তে পারেন।',
        'Your published reviews may be included in time-bounded offline destination packs so travellers can read them without internet access.',
      ],
      [
        'স্প্যাম, হয়রানি, মানহানি, মিথ্যা নিরাপত্তা তথ্য বা অন্য ব্যক্তির ব্যক্তিগত তথ্য (যেমন ফোন নম্বর, ঠিকানা বা অনুমতিহীন মুখের ছবি) পোস্ট করা নিষিদ্ধ।',
        'Spam, harassment, defamation, false safety information, or another person’s private details (such as phone numbers, addresses, or identifiable faces without consent) are not allowed.',
      ],
    ],
  },
  {
    heading: ['৩. অ্যাকাউন্ট, যাচাইকৃত সদস্য ও ট্যুর', '3. Accounts, Verified Members, and Tours'],
    paragraphs: [
      [
        'যাচাইকৃত সদস্য আবেদন ও ট্যুরমেট (TourMates) ফিচার ব্যবহারের জন্য ন্যূনতম বয়স ১৮ বছর হতে হবে এবং সঠিক ও নিজস্ব তথ্য দিতে হবে।',
        'You must be at least 18 years old and provide accurate, truthful details to apply for Verified Member status or participate in TourMates.',
      ],
    ],
    bullets: [
      [
        'নীতিমালা ভঙ্গ করলে মডারেটর যুক্তিসহ রিভিউ লুকাতে/প্রত্যাখ্যান করতে বা অ্যাকাউন্টে সীমাবদ্ধতা দিতে পারেন; প্রতিটি সিদ্ধান্ত অডিট লগে নথিভুক্ত থাকে।',
        'Moderators may hide or reject content or restrict accounts with a recorded reason; every enforcement action is written to an audit log.',
      ],
      [
        'প্রত্যাখ্যাত রিভিউ বা এনফোর্সমেন্ট সিদ্ধান্তের বিরুদ্ধে ৩০ দিনের মধ্যে আপিল করা যায়।',
        'You may appeal a rejected review or enforcement decision within 30 days.',
      ],
    ],
  },
  {
    heading: ['৪. মিডিয়া ও লাইসেন্স', '4. Media and licences'],
    paragraphs: [
      [
        'আপলোড করা ছবি বা ভিডিও অবশ্যই আপনার নিজের তোলা এবং প্রকাশের অধিকারসম্পন্ন হতে হবে। আপলোডের সময় ছবি ও ভিডিও থেকে EXIF ও অবস্থান তথ্য (GPS) সরিয়ে ফেলা হয়।',
        'Photos and videos you upload must be your own work that you have the right to publish. EXIF and location (GPS) metadata are stripped during processing.',
      ],
      [
        'গন্তব্য ও স্থানের আলোকচিত্রসমূহ সংশ্লিষ্ট উইকিমিডিয়া কমন্স / ক্রিয়েটিভ কমন্স বা পাবলিক ডোমেইন লাইসেন্সের অধীনে কৃতজ্ঞতাসহ প্রদর্শিত হয়।',
        'Destination and place photographs are displayed with attribution under their respective Wikimedia Commons, Creative Commons, or public-domain licences.',
      ],
    ],
  },
];

/** Versioned bilingual Terms and Conditions (Security.md 3.4, 10.2). */
export const TermsPage: React.FC = () => (
  <LegalDocument
    title={['ব্যবহারের শর্তাবলি', 'Terms and Conditions']}
    intro={[
      'অভিযাত্রী ব্যবহার করা, রিভিউ প্রকাশ করা এবং যাচাইকৃত সদস্য বা ট্যুর ফিচারে অংশগ্রহণের নিয়মাবলি নিচে দেওয়া হলো।',
      'These terms set out the rules for using Abhijatri, submitting reviews, and participating in Verified Member and Tour features.',
    ]}
    sections={SECTIONS}
  />
);
