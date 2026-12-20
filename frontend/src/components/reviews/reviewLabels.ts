import type { ComfortTier, ReviewCategory, ReviewLanguage, ReviewStatus, TravellerType } from '../../types';

type Pair = [bn: string, en: string];

/** Review.md 3.1 categories with a one-line prompt so ratings mean the same thing to everyone. */
export const CATEGORY_LABEL: Record<ReviewCategory, { name: Pair; prompt: Pair }> = {
  CLEANLINESS: {
    name: ['পরিচ্ছন্নতা', 'Cleanliness'],
    prompt: ['এলাকা, থাকার জায়গা ও শৌচাগার কতটা পরিষ্কার ছিল?', 'How clean were the area, stay and toilets?'],
  },
  ACCESSIBILITY: {
    name: ['প্রবেশযোগ্যতা', 'Accessibility'],
    prompt: ['শিশু, বয়স্ক বা চলাচলে অসুবিধা আছে এমন মানুষের জন্য যাওয়া কতটা সহজ?', 'How easy is it for children, older people or people with limited mobility?'],
  },
  HOSPITALITY: {
    name: ['আতিথেয়তা', 'Hospitality'],
    prompt: ['স্থানীয় মানুষ ও সেবাদাতাদের আচরণ কেমন ছিল?', 'How were you treated by locals and service providers?'],
  },
  FOOD: {
    name: ['খাবার', 'Food'],
    prompt: ['খাবারের মান ও বিকল্প কেমন ছিল?', 'How good were the food quality and choices?'],
  },
  TRANSPORT: {
    name: ['যাতায়াত', 'Transport'],
    prompt: ['যাওয়া-আসা ও স্থানীয় যানবাহন কতটা সহজ ও নির্ভরযোগ্য?', 'How easy and reliable were getting there and getting around?'],
  },
  SAFETY_PERCEPTION: {
    name: ['নিরাপত্তার অনুভূতি', 'Feeling of safety'],
    prompt: ['সেখানে আপনি কতটা নিরাপদ বোধ করেছেন?', 'How safe did you feel there?'],
  },
  VALUE: {
    name: ['খরচের মূল্য', 'Value for money'],
    prompt: ['খরচের তুলনায় অভিজ্ঞতা কেমন ছিল?', 'Was the experience worth what you paid?'],
  },
};

export const TRAVELLER_TYPES: [TravellerType, Pair][] = [
  ['SOLO', ['একা', 'Solo']],
  ['STUDENT', ['শিক্ষার্থী', 'Student']],
  ['COUPLE', ['দম্পতি', 'Couple']],
  ['FAMILY', ['পরিবার', 'Family']],
  ['GROUP', ['দল', 'Group']],
];

export const COMFORT_TIERS: [ComfortTier, Pair][] = [
  ['ECONOMY', ['সাশ্রয়ী', 'Economy']],
  ['STANDARD', ['স্ট্যান্ডার্ড', 'Standard']],
  ['PREMIUM', ['প্রিমিয়াম', 'Premium']],
];

export const REVIEW_LANGUAGES: [ReviewLanguage, Pair][] = [
  ['BN', ['বাংলা', 'Bangla']],
  ['EN', ['ইংরেজি', 'English']],
  ['MIXED', ['বাংলা-ইংরেজি মিশ্র', 'Mixed Bangla and English']],
];

/**
 * The `lang` for a review's title and body from its declared language (M1-28): `MIXED` (or unknown)
 * inherits the page language.
 */
export const reviewTextLang = (language: string | null | undefined): 'bn' | 'en' | undefined =>
  language === 'BN' ? 'bn' : language === 'EN' ? 'en' : undefined;

export const STATUS_LABEL: Record<ReviewStatus, Pair> = {
  PENDING: ['মডারেশনের অপেক্ষায়', 'Waiting for moderation'],
  UNDER_REVIEW: ['মডারেশন চলছে', 'Being moderated'],
  CHANGES_REQUESTED: ['সংশোধন প্রয়োজন', 'Changes requested'],
  PUBLISHED: ['প্রকাশিত', 'Published'],
  HIDDEN: ['সাময়িকভাবে লুকানো', 'Hidden'],
  REJECTED: ['প্রত্যাখ্যাত', 'Rejected'],
  WITHDRAWN: ['প্রত্যাহার করা হয়েছে', 'Withdrawn'],
  DELETED: ['মুছে ফেলা হয়েছে', 'Deleted'],
};

/** What each state means for the author, in one line (H02: the moderation state is clear). */
export const STATUS_HELP: Record<ReviewStatus, Pair> = {
  PENDING: ['একজন মডারেটর পড়ার পর এটি প্রকাশিত হবে। ততক্ষণ এটি অন্য কেউ দেখতে পান না।', 'A moderator reads it before it is published. Until then nobody else can see it.'],
  UNDER_REVIEW: ['একজন মডারেটর এখন এটি পড়ছেন। ততক্ষণ এটি অন্য কেউ দেখতে পান না।', 'A moderator is reading it now. Until then nobody else can see it.'],
  CHANGES_REQUESTED: ['মডারেটর কিছু বদলাতে বলেছেন। সম্পাদনা করে আবার পাঠালে এটি আবার মডারেশনে যাবে।', 'A moderator asked for changes. Edit it and send it again for moderation.'],
  PUBLISHED: ['সবাই এটি গন্তব্যের পাতায় দেখতে পান।', 'Everyone can see it on the destination page.'],
  HIDDEN: ['একটি রিপোর্ট বা মডারেটরের সিদ্ধান্তের অপেক্ষায় এটি সাময়িকভাবে লুকানো, আর রেটিং থেকে বাদ।', 'It is hidden for now while a report or a moderator decision is pending, and left out of the ratings.'],
  REJECTED: ['এটি প্রকাশ করা হয়নি। কারণ নিচে দেওয়া আছে; সময়ের মধ্যে আপিল করা যায়।', 'It was not published. The reason is below; you can appeal before the deadline.'],
  WITHDRAWN: ['আপনি এটি প্রত্যাহার করেছেন। এটি আর দেখা যায় না, রেটিংয়েও গোনা হয় না।', 'You withdrew it. It is no longer shown or counted in any rating.'],
  DELETED: ['এটি মুছে ফেলা হয়েছে এবং কোনো রেটিংয়ে গোনা হয় না।', 'It was deleted and is not counted in any rating.'],
};

/**
 * Whether a review's stars count, and why not (backend `RatingEligibility`, app/eligibility.py; H02).
 * Only ELIGIBLE counts in the Community Rating and only INELIGIBLE_GUEST in Guest Feedback.
 */
const ELIGIBILITY_TEXT: Record<string, Pair> = {
  NOT_EVALUATED: ['প্রকাশের সময় ঠিক হবে এটি কোন রেটিংয়ে গোনা হবে।', 'Whether it counts in a rating is decided when it is published.'],
  ELIGIBLE: ['এটি কমিউনিটি রেটিংয়ে গোনা হচ্ছে।', 'It counts in the Community Rating.'],
  INELIGIBLE_GUEST: ['অতিথির রিভিউ: এটি শুধু অতিথি মতামতে গোনা হয়, কমিউনিটি রেটিংয়ে নয়।', 'A guest review: it counts in Guest Feedback only, not in the Community Rating.'],
  INELIGIBLE_UNVERIFIED: ['প্রকাশের সময় আপনার যাচাইকৃত সদস্য (Verified Member) পরিচয় ছিল না, তাই এটি দেখা যায় কিন্তু কোনো রেটিংয়ে গোনা হয় না।', 'You were not a Verified Member when it was published, so it is shown but not counted in any rating.'],
  INELIGIBLE_DUPLICATE: ['একই গন্তব্য ও মাসে আপনার আরেকটি রিভিউ আগে থেকেই গোনা হচ্ছে, তাই এটি গোনা হয় না।', 'Another review of yours for the same destination and month already counts, so this one does not.'],
  INELIGIBLE_CONFLICT: ['একজন মডারেটর স্বার্থের সংঘাত চিহ্নিত করেছেন, তাই এটি কোনো রেটিংয়ে গোনা হয় না।', 'A moderator recorded a conflict of interest, so it is not counted in any rating.'],
  INELIGIBLE_REPORTED: ['একটি গুরুতর রিপোর্ট খোলা আছে; মীমাংসা না হওয়া পর্যন্ত এটি রেটিংয়ে গোনা হয় না।', 'A serious report is open; it is not counted until the report is settled.'],
  INELIGIBLE_REMOVED: ['এটি প্রকাশিত নেই, তাই কোনো রেটিংয়ে গোনা হয় না।', 'It is not published, so it is not counted in any rating.'],
  INELIGIBLE_INVALID: ['ভ্রমণের মাস বা প্রয়োজনীয় তথ্য ঠিক নেই, তাই এটি রেটিংয়ে গোনা হয় না।', 'The visit month or a required detail is not valid, so it is not counted.'],
};
export const eligibilityText = (code: string): Pair => ELIGIBILITY_TEXT[code] ?? ['রেটিংয়ে গোনার অবস্থা জানা নেই।', 'Whether it counts in a rating is not known.'];

/** Field-error codes from the API (errors.py _FIELD_CODES) as user-facing text. */
export const FIELD_ERROR_LABEL: Record<string, Pair> = {
  REQUIRED: ['এই ঘরটি পূরণ করুন।', 'This field is required.'],
  TOO_SHORT: ['লেখাটি খুব ছোট।', 'This is too short.'],
  TOO_LONG: ['লেখাটি খুব বড়।', 'This is too long.'],
  TOO_SMALL: ['মানটি খুব কম।', 'This value is too small.'],
  TOO_LARGE: ['মানটি খুব বেশি।', 'This value is too large.'],
  INVALID_DATE: ['তারিখটি সঠিক নয়।', 'This date is not valid.'],
  INVALID_UUID: ['নির্বাচনটি সঠিক নয়।', 'This selection is not valid.'],
  INVALID_VALUE: ['মানটি গ্রহণযোগ্য নয়।', 'This value is not accepted.'],
  UNKNOWN_FIELD: ['অপ্রত্যাশিত তথ্য পাঠানো হয়েছে।', 'An unexpected field was sent.'],
};

/** States of a review's photo or video (backend `ck_review_media_state`), never shown as raw codes (M1-23). */
const MEDIA_STATE_LABEL: Record<string, Pair> = {
  awaiting_upload: ['আপলোডের অপেক্ষায়', 'Waiting for upload'],
  pending: ['মডারেটরের অপেক্ষায়', 'Waiting for a moderator'],
  approved: ['অনুমোদিত', 'Approved'],
  rejected: ['প্রত্যাখ্যাত', 'Rejected'],
  removed: ['সরানো হয়েছে', 'Removed'],
};
export const mediaStateLabel = (state: string): Pair => MEDIA_STATE_LABEL[state] ?? ['অবস্থা জানা নেই', 'State not known'];

/** States of one revision of a review (backend `RevisionStatus`) (M1-23). */
const REVISION_STATUS_LABEL: Record<string, Pair> = {
  PENDING: ['মডারেশনের অপেক্ষায়', 'Waiting for moderation'],
  PUBLISHED: ['প্রকাশিত', 'Published'],
  REJECTED: ['প্রত্যাখ্যাত', 'Rejected'],
  TOMBSTONED: ['মুছে ফেলা হয়েছে', 'Deleted'],
  SUPERSEDED: ['পরের সংস্করণে বদলানো', 'Replaced by a later version'],
};
export const revisionStatusLabel = (status: string): Pair => REVISION_STATUS_LABEL[status] ?? ['অবস্থা জানা নেই', 'State not known'];

/**
 * The choices for a review select as the server's `/review-parameters` lists them (labels in both
 * languages), or the local list while those are not loaded, e.g. offline with nothing stored (M1-29).
 */
export function serverOptions<T extends string>(
  server: { value: T; label: { bn: string; en: string } }[] | undefined,
  local: [T, Pair][],
): [T, Pair][] {
  return server && server.length > 0 ? server.map((option) => [option.value, [option.label.bn, option.label.en]]) : local;
}
