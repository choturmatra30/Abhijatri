import { useEffect } from 'react';

type Translate = (bn: string, en: string) => string;

/**
 * Every page has its own title in the reader's language (#167, WCAG 2.4.2): tabs, bookmarks, history and a
 * screen reader say which page opened. The first match wins, so specific paths come before general ones.
 * Pages that show a name (a guide, a tour, a post) set it themselves with `usePageTitle`; here they get null.
 */
const ROUTE_TITLES: [RegExp, string, string][] = [
  [/^\/$/, 'হোম', 'Home'],
  [/^\/guest$/, 'অতিথি হিসেবে শুরু', 'Continue as a guest'],
  [/^\/login$/, 'সাইন ইন', 'Sign in'],
  [/^\/register$/, 'অ্যাকাউন্ট খুলুন', 'Create an account'],
  [/^\/verify-email$/, 'ইমেইল যাচাই', 'Verify your email'],
  [/^\/forgot-password$/, 'পাসওয়ার্ড ভুলে গেছেন', 'Forgot password'],
  [/^\/reset-password$/, 'নতুন পাসওয়ার্ড', 'Reset password'],
  [/^\/overview$/, 'সারসংক্ষেপ', 'Overview'],
  [/^\/privacy$/, 'গোপনীয়তা নীতি', 'Privacy policy'],
  [/^\/terms$/, 'ব্যবহারের শর্তাবলি', 'Terms of use'],
  [/^\/takedown$/, 'কনটেন্ট সরানোর অনুরোধ', 'Takedown request'],
  [/^\/destinations$/, 'গন্তব্য', 'Destinations'],
  [/^\/planner$/, 'খরচের পরিকল্পনা', 'Cost planner'],
  [/^\/offline-packs$/, 'অফলাইন প্যাক', 'Offline packs'],
  [/^\/trips$/, 'সংরক্ষিত ভ্রমণ', 'Saved trips'],
  [/^\/trips\/[^/]+$/, 'ভ্রমণ পরিকল্পনা', 'Trip plan'],
  [/^\/trip-costs$/, 'ভ্রমণের আসল খরচ', 'Real trip costs'],
  [/^\/ledgers\/new$/, 'নতুন খরচের হিসাব', 'New cost split'],
  [/^\/ledgers\/join$/, 'খরচের হিসাবে যোগ দিন', 'Join a cost split'],
  [/^\/ledgers(\/.*)?$/, 'খরচ ভাগাভাগি', 'Cost splitter'],
  [/^\/communities\/new$/, 'নতুন কমিউনিটি', 'New community'],
  [/^\/communities\/invitations$/, 'কমিউনিটির আমন্ত্রণ', 'Community invitations'],
  [/^\/communities\/join$/, 'কমিউনিটিতে যোগ দিন', 'Join a community'],
  [/^\/communities\/blocked$/, 'ব্লক করা সদস্য', 'Blocked members'],
  [/^\/communities\/posts\/[^/]+\/edit$/, 'পোস্ট সম্পাদনা', 'Edit post'],
  [/^\/communities\/posts\/[^/]+$/, 'কমিউনিটি পোস্ট', 'Community post'],
  [/^\/communities\/[^/]+\/new$/, 'নতুন পোস্ট', 'New post'],
  [/^\/communities\/[^/]+\/my-posts$/, 'আমার পোস্ট', 'My posts'],
  [/^\/communities\/[^/]+\/members$/, 'সদস্য', 'Members'],
  [/^\/communities\/[^/]+\/moderation$/, 'মডারেশন', 'Moderation'],
  [/^\/communities\/[^/]+\/manage$/, 'কমিউনিটি পরিচালনা', 'Manage community'],
  [/^\/communities$/, 'কমিউনিটি', 'Communities'],
  [/^\/reviews\/write$/, 'রিভিউ লিখুন', 'Write a review'],
  [/^\/reviews\/receipt$/, 'রিসিপ্ট দিয়ে দেখুন', 'Check with receipt'],
  [/^\/reviews$/, 'রিভিউ', 'Reviews'],
  [/^\/health$/, 'সিস্টেমের অবস্থা', 'System status'],
  [/^\/verify\/status$/, 'যাচাইয়ের অবস্থা', 'Verification status'],
  [/^\/(verify|account\/verification)$/, 'পরিচয় যাচাই', 'Identity verification'],
  [/^\/tours\/find\/people$/, 'সঙ্গী খুঁজুন', 'Find people'],
  [/^\/tours\/find$/, 'ট্যুর খুঁজুন', 'Find tours'],
  [/^\/tours\/new$/, 'নতুন ট্যুর', 'Create a tour'],
  [/^\/tours\/preferences$/, 'ভ্রমণের পছন্দ', 'Travel preferences'],
  [/^\/tours\/requests$/, 'যোগ দেওয়ার অনুরোধ', 'Join requests'],
  [/^\/tours\/invitations$/, 'ট্যুরের আমন্ত্রণ', 'Tour invitations'],
  [/^\/tours$/, 'ট্যুর', 'Tours'],
  [/^\/t\/[^/]+$/, 'ট্যুর', 'Tour'],
  [/^\/account\/reviews\/[^/]+\/edit$/, 'রিভিউ সম্পাদনা', 'Edit review'],
  [/^\/account\/reviews\/[^/]+$/, 'আমার রিভিউ', 'My review'],
  [/^\/account\/reviews$/, 'আমার রিভিউ', 'My reviews'],
  [/^\/account\/appeals$/, 'আপিল', 'Appeals'],
  [/^\/account\/reports$/, 'আমার রিপোর্ট', 'My reports'],
  [/^\/account\/notifications$/, 'নোটিফিকেশন', 'Notifications'],
  [/^\/account\/delete$/, 'অ্যাকাউন্ট মুছুন', 'Delete account'],
  [/^\/account$/, 'অ্যাকাউন্ট', 'Account'],
];

/** Pages that name what they show (a guide, a tour); they set the title when the name is known. */
const NAMED_PAGES = [/^\/destinations\/[^/]+(\/places\/[^/]+)?$/, /^\/tours\/[^/]+(\/[^/]+)?$/, /^\/communities\/[^/]+$/];

/** The page's own title, or null for a page that sets its own name, or 'not found' for an unknown address. */
export function routeTitle(pathname: string, t: Translate): string | null {
  const path = pathname.length > 1 ? pathname.replace(/\/+$/, '') : pathname;
  for (const [pattern, bn, en] of ROUTE_TITLES) if (pattern.test(path)) return t(bn, en);
  if (NAMED_PAGES.some((pattern) => pattern.test(path))) return null;
  return t('পাতাটি পাওয়া যায়নি', 'Page not found');
}

/**
 * #264: a description for every page in the reader's language (search results; `index.html` holds the bilingual one
 * link previews read). By area; the first match wins; anything else gets the app's own description.
 */
const ROUTE_DESCRIPTIONS: [RegExp, string, string][] = [
  [/^\/destinations\/[^/]+\/places\/[^/]+$/, 'জায়গার বিবরণ, যাওয়ার উপায়, খোলার সময় ও ভ্রমণকারীদের রিভিউ।', 'A place to visit: how to get there, opening hours and travellers\' reviews.'],
  [/^\/destinations\/[^/]+$/, 'গন্তব্যের গাইড: দেখার জায়গা, সতর্কতা, জরুরি নম্বর ও ভ্রমণকারীদের রিভিউ; ইন্টারনেট ছাড়াও পড়া যায়।', 'A destination guide: places to see, advisories, emergency numbers and travellers\' reviews, readable offline.'],
  [/^\/destinations$/, 'বাংলাদেশের গন্তব্যগুলোর গাইড: দেখার জায়গা, সতর্কতা, জরুরি নম্বর ও রিভিউ।', 'Guides to destinations across Bangladesh: places to see, advisories, emergency numbers and reviews.'],
  [/^\/planner$/, 'তারিখ, দলের আকার আর পছন্দ দিয়ে ভ্রমণের খরচের হিসাব করুন; প্রতিটি দামের সূত্র ও তারিখসহ।', 'Estimate a trip\'s cost in taka from your dates, group size and choices, with the source and date of every price.'],
  [/^\/offline-packs$/, 'গন্তব্যের গাইড ফোনে রাখুন, ইন্টারনেট ছাড়াও পড়ার জন্য।', 'Keep destination guides on your phone to read without internet.'],
  [/^\/trips(\/[^/]+)?$/, 'আপনার সংরক্ষিত ভ্রমণ পরিকল্পনা ও খরচের হিসাব।', 'Your saved trip plans and cost estimates.'],
  [/^\/trip-costs$/, 'ভ্রমণকারীদের জানানো আসল ভ্রমণ খরচ।', 'What trips really cost, as reported by travellers.'],
  [/^\/ledgers(\/.*)?$/, 'দলের ভ্রমণ খরচ লিখুন, কে কত দেবেন দেখুন আর পরিশোধ নিশ্চিত করুন।', 'Record a group trip\'s shared spending, see who owes whom and confirm settlements.'],
  [/^\/communities(\/.*)?$/, 'ভ্রমণকারীদের কমিউনিটিতে প্রশ্ন করুন, অভিজ্ঞতা ভাগ করুন।', 'Ask questions and share experiences in travellers\' communities.'],
  [/^\/(reviews|account\/reviews)(\/.*)?$/, 'গন্তব্য ও জায়গার রিভিউ পড়ুন ও লিখুন; মডারেশনের পর প্রকাশিত।', 'Read and write reviews of destinations and places, published after moderation.'],
  [/^\/(tours|t)(\/.*)?$/, 'যাচাইকৃত প্রাপ্তবয়স্ক সদস্যদের সাথে ট্যুর খুঁজুন বা তৈরি করুন।', 'Find or create tours with verified adult members.'],
  [/^\/(verify|account\/verification)(\/.*)?$/, 'যাচাইকৃত সদস্য হয়ে ট্যুর ও কমিউনিটিতে যোগ দিন।', 'Become a Verified Member to join tours and communities.'],
  [/^\/(login|register|verify-email|forgot-password|reset-password|guest)$/, 'অভিযাত্রীতে সাইন ইন করুন, অ্যাকাউন্ট খুলুন বা অতিথি হিসেবে দেখুন।', 'Sign in to Abhijatri, create an account or explore as a guest.'],
  [/^\/(privacy|terms|takedown)$/, 'অভিযাত্রীর গোপনীয়তা নীতি, ব্যবহারের শর্তাবলি ও কনটেন্ট সরানোর অনুরোধ।', 'Abhijatri\'s privacy policy, terms of use and content takedown requests.'],
];

const APP_DESCRIPTION: [string, string] = [
  'বাংলায় বাংলাদেশের ভ্রমণ গাইড, খরচের হিসাব, অফলাইন প্যাক ও যাচাইকৃত ভ্রমণসঙ্গী।',
  'A Bangla-first offline travel companion for Bangladesh: guides, cost estimates, offline packs and verified travel companions.',
];

/** The page's description in the reader's language; never empty. */
export function routeDescription(pathname: string, t: Translate): string {
  const path = pathname.length > 1 ? pathname.replace(/\/+$/, '') : pathname;
  for (const [pattern, bn, en] of ROUTE_DESCRIPTIONS) if (pattern.test(path)) return t(bn, en);
  return t(...APP_DESCRIPTION);
}

/** Keeps `<meta name="description">` on the page's description (created if missing). */
export function usePageDescription(description: string): void {
  useEffect(() => {
    let meta = document.querySelector<HTMLMetaElement>('meta[name="description"]');
    if (!meta) {
      meta = document.createElement('meta');
      meta.name = 'description';
      document.head.appendChild(meta);
    }
    meta.content = description;
  }, [description]);
}

/** "সাজেক ভ্যালি | অভিযাত্রী". */
export const fullTitle = (page: string, t: Translate): string => `${page} | ${t('অভিযাত্রী', 'Abhijatri')}`;

/** Sets the browser title while a page is shown; null leaves it to the page. */
export function usePageTitle(page: string | null, t: Translate): void {
  useEffect(() => {
    if (page) document.title = fullTitle(page, t);
  }, [page, t]);
}
