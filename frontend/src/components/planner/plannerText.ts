/**
 * Bangla / English text for the planner and saved trips (E08, E09). Pairs are `[bn, en]` for `t(...)`.
 * Server text (item names, unit labels, warnings, assumptions, disclaimer) already arrives as `{ bn, en }`
 * and is shown with `pick`; only the screen's own words live here.
 */

import type { ConfidenceLabel, PlannerSourceType, PlannerTier } from '../../types/planner';

export type Pair = [string, string];

export const TIER_LABEL: Record<PlannerTier, Pair> = {
  economy: ['সাশ্রয়ী', 'Economy'],
  standard: ['সাধারণ', 'Standard'],
  premium: ['প্রিমিয়াম', 'Premium'],
};

export const SOURCE_LABEL: Record<PlannerSourceType, Pair> = {
  official: ['সরকারি সূত্র', 'Official source'],
  verified_operator: ['প্রতিষ্ঠানের প্রকাশিত দাম', 'Operator published price'],
  community_report: ['সংবাদ / যাত্রীর তথ্য', 'News or traveller report'],
};

export const CONFIDENCE_STYLE: Record<ConfidenceLabel, string> = {
  High: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200',
  Medium: 'bg-amber-100 text-amber-900 dark:bg-amber-950/50 dark:text-amber-200',
  Low: 'bg-red-100 text-red-900 dark:bg-red-950/50 dark:text-red-200',
};

export const GROUP_LABEL: Record<string, Pair> = {
  intercity_transport: ['যাতায়াত (শহর থেকে শহর)', 'Getting there'],
  accommodation: ['থাকা', 'Stay'],
  local_transport: ['স্থানীয় যাতায়াত', 'Getting around'],
  optional: ['ঐচ্ছিক কার্যক্রম', 'Optional activities'],
  required: ['সবসময় হিসাবে থাকে', 'Always included'],
};

export const TEXT = {
  plannerTitle: ['ভ্রমণ খরচ পরিকল্পনা', 'Trip cost planner'] as Pair,
  plannerIntro: [
    'যাচাইকৃত, সূত্র ও তারিখসহ দামের তালিকা থেকে ভ্রমণের আনুমানিক খরচ। এটি সিদ্ধান্তে সাহায্যের জন্য, দামের নিশ্চয়তা নয়।',
    'An estimate from a source-dated price catalogue. It helps you decide; it is not a quotation or a price guarantee.',
  ] as Pair,
  destination: ['গন্তব্য', 'Destination'] as Pair,
  chooseDestination: ['গন্তব্য বেছে নিন', 'Choose a destination'] as Pair,
  noDestinations: ['এখনো কোনো গন্তব্যের দাম প্রকাশিত হয়নি', 'No destination has published prices yet'] as Pair,
  noDestinationsHint: [
    'দাম যাচাই করে প্রকাশ হলে এখানে দেখা যাবে।',
    'Destinations appear here once their prices are verified and published.',
  ] as Pair,
  startDate: ['শুরুর তারিখ', 'Start date'] as Pair,
  days: ['দিন', 'Days'] as Pair,
  nights: ['রাত', 'Nights'] as Pair,
  nightsHint: ['খালি রাখলে দিন − ১', 'Leave empty for days − 1'] as Pair,
  party: ['যাত্রী সংখ্যা', 'Travellers'] as Pair,
  tier: ['খরচের ধরন', 'Comfort tier'] as Pair,
  mealsPerDay: ['দিনে খাবার (বেলা)', 'Meals per day'] as Pair,
  vehicleDays: ['স্থানীয় গাড়ি (দিন)', 'Local vehicle (days)'] as Pair,
  vehicleDaysHint: ['খালি রাখলে সব দিন', 'Leave empty for every day'] as Pair,
  notNeeded: ['দরকার নেই', 'Not needed'] as Pair,
  travellerTypes: ['যাত্রীর ধরন (ঐচ্ছিক)', 'Traveller types (optional)'] as Pair,
  travellerTypesHint: [
    'শুধু দেখানোর জন্য; দামে প্রভাব নেই।',
    'Shown with the estimate only; prices do not change.',
  ] as Pair,
  adults: ['প্রাপ্তবয়স্ক', 'Adults'] as Pair,
  students: ['শিক্ষার্থী', 'Students'] as Pair,
  children: ['শিশু', 'Children'] as Pair,
  calculate: ['খরচ হিসাব করুন', 'Calculate the cost'] as Pair,
  calculating: ['হিসাব হচ্ছে…', 'Calculating…'] as Pair,
  loadingOptions: ['বিকল্প লোড হচ্ছে…', 'Loading options…'] as Pair,
  notPriced: ['দাম নেই', 'Not priced'] as Pair,
  stale: ['পুরোনো দাম', 'Stale price'] as Pair,
  fresh: ['হালনাগাদ', 'Current'] as Pair,
  demoBanner: [
    'এই দামগুলো শুধু পরীক্ষার জন্য বানানো, গবেষণা করা নয়।',
    'These are demo prices for testing, not researched prices.',
  ] as Pair,
  resultTitle: ['আনুমানিক খরচ', 'Estimated cost'] as Pair,
  low: ['কম', 'Low'] as Pair,
  expected: ['সম্ভাব্য', 'Expected'] as Pair,
  high: ['বেশি', 'High'] as Pair,
  groupTotal: ['দলের মোট', 'Group total'] as Pair,
  perPerson: ['জনপ্রতি', 'Per person'] as Pair,
  shared: ['ভাগ করা খরচ', 'Shared costs'] as Pair,
  individual: ['ব্যক্তিগত খরচ', 'Individual costs'] as Pair,
  sharedTag: ['ভাগ করা', 'Shared'] as Pair,
  individualTag: ['ব্যক্তিগত', 'Individual'] as Pair,
  confidence: ['নির্ভরযোগ্যতা', 'Confidence'] as Pair,
  lines: ['খরচের তালিকা', 'Itemised costs'] as Pair,
  quantity: ['পরিমাণ', 'Quantity'] as Pair,
  periods: ['মেয়াদ (মৌসুম সহ)', 'Periods (with season)'] as Pair,
  source: ['সূত্র', 'Source'] as Pair,
  verifiedOn: ['যাচাই', 'Verified'] as Pair,
  validUntil: ['মেয়াদ শেষ', 'Valid until'] as Pair,
  openSource: ['সূত্র দেখুন', 'Open source'] as Pair,
  assumptions: ['ধরে নেওয়া বিষয়', 'Assumptions'] as Pair,
  warnings: ['সতর্কতা', 'Warnings'] as Pair,
  noData: ['দাম পাওয়া যায়নি (মোটে নেই)', 'No price available (not in the total)'] as Pair,
  expired: ['মেয়াদোত্তীর্ণ দাম বাদ দেওয়া হয়েছে', 'Expired prices left out'] as Pair,
  roundingNote: [
    'প্রতিটি সংখ্যা নিকটতম ১০ টাকায় দেখানো; তাই লাইনগুলোর যোগফল মোটের সাথে না মিলতে পারে।',
    'Each figure is rounded to the nearest BDT 10, so the lines may not add up to the total shown.',
  ] as Pair,
  asOf: ['হিসাবের তারিখ', 'Calculated on'] as Pair,
  rulesVersion: ['নিয়ম সংস্করণ', 'Rules version'] as Pair,
  save: ['ভ্রমণ সংক্ষেপ হিসেবে সংরক্ষণ', 'Save as a trip brief'] as Pair,
  saveSignIn: [
    'সংক্ষেপ সংরক্ষণ করতে সাইন ইন করুন। হিসাবটি এই পাতায় থাকবে।',
    'Sign in to save a trip brief. The estimate stays on this page.',
  ] as Pair,
  saveOffline: ['সংরক্ষণ করতে ইন্টারনেট সংযোগ লাগবে।', 'Saving needs an internet connection.'] as Pair,
  signIn: ['সাইন ইন', 'Sign in'] as Pair,
  briefTitle: ['শিরোনাম', 'Title'] as Pair,
  notes: ['নোট', 'Notes'] as Pair,
  contacts: ['যোগাযোগ (ঐচ্ছিক, সর্বোচ্চ ৫টি)', 'Contacts (optional, up to 5)'] as Pair,
  contactsPrivacy: [
    'যোগাযোগের তথ্য সার্ভারে এনক্রিপ্ট করে রাখা হয় এবং এই ডিভাইসে অফলাইনে রাখা হয় না।',
    'Contacts are encrypted on the server and are not kept on this device for offline use.',
  ] as Pair,
  contactName: ['নাম', 'Name'] as Pair,
  contactPhone: ['ফোন', 'Phone'] as Pair,
  contactNote: ['নোট', 'Note'] as Pair,
  addContact: ['যোগাযোগ যোগ করুন', 'Add a contact'] as Pair,
  remove: ['সরান', 'Remove'] as Pair,
  cancel: ['বাতিল', 'Cancel'] as Pair,
  saving: ['সংরক্ষণ হচ্ছে…', 'Saving…'] as Pair,
  saveButton: ['সংরক্ষণ করুন', 'Save'] as Pair,
  savedTitle: ['সংরক্ষিত ভ্রমণ', 'Saved trips'] as Pair,
  savedSignIn: ['সংরক্ষিত ভ্রমণ দেখতে সাইন ইন করুন।', 'Sign in to see your saved trips.'] as Pair,
  savedEmpty: ['এখনো কোনো ভ্রমণ সংরক্ষণ করা হয়নি', 'No saved trips yet'] as Pair,
  savedEmptyHint: [
    'খরচ পরিকল্পনায় হিসাব করে "ভ্রমণ সংক্ষেপ হিসেবে সংরক্ষণ" চাপুন।',
    'Calculate a cost in the planner and choose "Save as a trip brief".',
  ] as Pair,
  openPlanner: ['খরচ পরিকল্পনা খুলুন', 'Open the cost planner'] as Pair,
  loadingSaved: ['সংরক্ষিত ভ্রমণ লোড হচ্ছে…', 'Loading saved trips…'] as Pair,
  loadMore: ['আরও দেখুন', 'Load more'] as Pair,
  loading: ['লোড হচ্ছে…', 'Loading…'] as Pair,
  pricesChanged: ['দাম বদলেছে', 'Prices changed'] as Pair,
  pricesChangedHint: [
    'এই সংক্ষেপ তৈরির পর দামের তালিকা বদলেছে। নতুন দামে আবার হিসাব করতে পারেন।',
    'The price catalogue changed after this brief was saved. You can recalculate with today’s prices.',
  ] as Pair,
  demo: ['পরীক্ষার দাম', 'Demo prices'] as Pair,
  offlineCopy: [
    'অফলাইন: এই ডিভাইসে রাখা কপি দেখাচ্ছে (যোগাযোগ ছাড়া)। পরিবর্তন করতে সংযোগ লাগবে।',
    'Offline: showing the copy kept on this device (without contacts). Changes need a connection.',
  ] as Pair,
  offlineNone: [
    'অফলাইনে এই ভ্রমণের কোনো কপি এই ডিভাইসে নেই।',
    'There is no copy of this trip on this device for offline use.',
  ] as Pair,
  back: ['সংরক্ষিত ভ্রমণে ফিরুন', 'Back to saved trips'] as Pair,
  edit: ['সম্পাদনা', 'Edit'] as Pair,
  recalculate: ['আজকের দামে আবার হিসাব', 'Recalculate with today’s prices'] as Pair,
  recalculating: ['হিসাব হচ্ছে…', 'Recalculating…'] as Pair,
  copy: ['কপি করুন', 'Make a copy'] as Pair,
  delete: ['মুছুন', 'Delete'] as Pair,
  deleteConfirmTitle: ['এই ভ্রমণ সংক্ষেপ মুছবেন?', 'Delete this trip brief?'] as Pair,
  deleteConfirmBody: [
    'সংক্ষেপ, নোট ও যোগাযোগ স্থায়ীভাবে মুছে যাবে।',
    'The brief, its notes and contacts are deleted permanently.',
  ] as Pair,
  deleting: ['মুছে ফেলা হচ্ছে…', 'Deleting…'] as Pair,
  conflict: [
    'অন্য কোথাও এই সংক্ষেপ বদলানো হয়েছে। সর্বশেষ সংস্করণ লোড করে আবার চেষ্টা করুন।',
    'This brief was changed elsewhere. Reload the latest version and try again.',
  ] as Pair,
  reload: ['আবার লোড করুন', 'Reload'] as Pair,
  recalcChanged: ['নতুন দামে মোট বদলেছে। আগের প্রত্যাশিত মোট:', 'The total changed with today’s prices. Previous expected total:'] as Pair,
  recalcSame: ['আজকের দামেও মোট একই আছে।', 'The total is the same with today’s prices.'] as Pair,
  limitReached: ['সর্বোচ্চ ৫০টি সংক্ষেপ রাখা যায়। পুরোনো কোনোটি মুছে আবার চেষ্টা করুন।', 'You can keep up to 50 briefs. Delete an old one and try again.'] as Pair,
  notFound: ['এই ভ্রমণ সংক্ষেপ পাওয়া যায়নি।', 'This trip brief was not found.'] as Pair,
  planCost: ['এই গন্তব্যের খরচ পরিকল্পনা', 'Plan the cost of this trip'] as Pair,
  people: ['জন', 'people'] as Pair,
  daysUnit: ['দিন', 'days'] as Pair,
  notItinerary: ['এটি দিনভিত্তিক ভ্রমণসূচি নয়।', 'This is not a day-by-day itinerary.'] as Pair,
  savedOn: ['হালনাগাদ', 'Updated'] as Pair,
};
