/**
 * Fixed Cost Splitter terms (design 8.1; added to Docs/UI-Architecture.md 1.1) and error wording.
 * Pending money is never called "paid" or "settled" (constraint 3, CST UI test).
 */

import { ApiError } from '../../api/client';
import { InputError } from './money';

type T = (bn: string, en: string) => string;

export const TERMS = {
  ledger: ['খরচের খাতা', 'Ledger'],
  ledgers: ['খরচের খাতা', 'Ledgers'],
  expense: ['খরচ', 'Expense'],
  paidBy: ['পরিশোধ করেছেন', 'Paid by'],
  split: ['ভাগ', 'Split'],
  youOwe: ['আপনি দেবেন', 'You owe'],
  youGetBack: ['আপনি পাবেন', 'You get back'],
  settled: ['আপনার হিসাব মিলে গেছে', 'You are all square'],
  settleUp: ['হিসাব মেটান', 'Settle up'],
  settlement: ['পরিশোধ', 'Settlement'],
  waiting: ['নিশ্চিতকরণের অপেক্ষায়', 'Waiting for confirmation'],
  correction: ['সংশোধনের অনুরোধ', 'Correction request'],
  plannedBudget: ['পরিকল্পিত বাজেট', 'Planned budget'],
  waitingToSync: ['সিঙ্ক হওয়ার অপেক্ষায়', 'Waiting to sync'],
} as const satisfies Record<string, readonly [string, string]>;

export const term = (t: T, key: keyof typeof TERMS) => t(TERMS[key][0], TERMS[key][1]);

/** The "Abhijatri never moves money" notice (design 3, every money screen). */
export const NEVER_MOVES_MONEY: readonly [string, string] = [
  'অভিযাত্রী কখনো টাকা পাঠায় না, রাখে না বা চায় না। এখানে শুধু হিসাব রাখা হয়; টাকা আপনারা নিজেরা বিকাশ, নগদ, নগদ টাকা বা ব্যাংকে দেন।',
  'Abhijatri never moves, holds or asks for money. It only keeps the account; you pay each other yourselves by bKash, Nagad, cash or bank.',
];

export const CATEGORY_LABELS: Record<string, readonly [string, string]> = {
  intercity_transport: ['দূরপাল্লার যাতায়াত', 'Intercity transport'],
  accommodation: ['থাকা', 'Accommodation'],
  food: ['খাবার', 'Food'],
  local_transport: ['স্থানীয় যাতায়াত', 'Local transport'],
  entry_fee: ['প্রবেশ ফি', 'Entry fees'],
  guide_permit: ['গাইড ও অনুমতি', 'Guide and permits'],
  activity: ['কার্যক্রম', 'Activities'],
  other: ['অন্যান্য', 'Other'],
};
export const CATEGORIES = Object.keys(CATEGORY_LABELS);

export const METHOD_LABELS: Record<string, readonly [string, string]> = {
  BKASH: ['বিকাশ', 'bKash'], NAGAD: ['নগদ', 'Nagad'], ROCKET: ['রকেট', 'Rocket'], CASH: ['নগদ টাকা', 'Cash'], BANK: ['ব্যাংক', 'Bank'], OTHER: ['অন্যান্য', 'Other'],
};

export const SPLIT_LABELS: Record<string, readonly [string, string]> = {
  EQUAL: ['সমান ভাগ', 'Equal'], EXACT: ['টাকার অঙ্কে', 'Amounts'], PERCENT: ['শতাংশে', 'Percent'], SHARES: ['অংশে', 'Shares'],
};

const FIELD_CODES: Record<string, readonly [string, string]> = {
  REQUIRED: ['এটি দিতে হবে।', 'This is required.'],
  INVALID_VALUE: ['সংখ্যাটি পড়া যাচ্ছে না।', 'This number cannot be read.'],
  TOO_PRECISE: ['পয়সা দুই ঘর পর্যন্ত লিখুন।', 'Use at most 2 decimal places.'],
  OUT_OF_RANGE: ['পরিমাণ ০-এর বেশি এবং ৳১০,০০,০০০-এর মধ্যে হতে হবে।', 'Must be above 0 and at most ৳10,00,000.'],
  MUST_ADD_UP: ['মোট অঙ্কের সাথে মিলছে না।', 'These do not add up to the total.'],
  DUPLICATE: ['একই ব্যক্তি দুবার আছেন।', 'The same person appears twice.'],
  EMPTY: ['অন্তত একজনকে বেছে নিন।', 'Choose at least one person.'],
  TOO_SHORT: ['আরেকটু বিস্তারিত লিখুন।', 'Please write a little more.'],
  TOO_LONG: ['লেখাটি বেশি লম্বা।', 'This is too long.'],
  LOOKS_LIKE_ACCOUNT_NUMBER: ['এখানে অ্যাকাউন্ট বা পিন নম্বর লিখবেন না।', "Don't write account or PIN numbers here."],
  DATES_REQUIRED: ['দৈনিক বাজেটের জন্য তারিখ দিন, অথবা পুরো ভ্রমণের হিসাব বেছে নিন।', 'Add dates to use a daily budget, or choose per trip.'],
  BEFORE_START: ['শেষের তারিখ শুরুর আগে হতে পারে না।', 'The end date cannot be before the start.'],
  PARTICIPANT_INACTIVE: ['এই ব্যক্তি খাতা ছেড়ে গেছেন।', 'This person has left the ledger.'],
};

const ERROR_CODES: Record<string, readonly [string, string]> = {
  NOT_FOUND: ['খাতাটি পাওয়া যায়নি বা আপনি এতে নেই।', 'This ledger was not found, or you are not in it.'],
  FORBIDDEN: ['এটি করার অনুমতি আপনার নেই।', 'You are not allowed to do this.'],
  NOT_AUTHOR: ['শুধু যিনি খরচটি লিখেছেন তিনিই বদলাতে পারেন। সংশোধনের অনুরোধ পাঠান।', 'Only the person who added this expense can change it. Request a correction instead.'],
  STALE_VERSION: ['এর মধ্যে খরচটি বদলেছে। নতুন সংস্করণ দেখে আবার চেষ্টা করুন।', 'This changed in the meantime. Look at the new version and try again.'],
  CORRECTION_SUPERSEDED: ['খরচটি এর মধ্যে বদলেছে; আবার অনুরোধ করুন।', 'The expense changed; ask again.'],
  OVERPAY_NOT_ACKNOWLEDGED: ['এটি আপনার দেনার চেয়ে বেশি। নিশ্চিত হলে টিক দিন।', 'This is more than you owe. Tick the box if you are sure.'],
  LEDGER_CLOSED: ['খাতাটি বন্ধ।', 'This ledger is closed.'],
  LEDGER_LIMIT: ['একসাথে সর্বোচ্চ ২০টি খোলা খাতা রাখা যায়। একটি বন্ধ করে আবার চেষ্টা করুন।', 'You can have at most 20 open ledgers. Close one and try again.'],
  LEDGER_FULL: ['খাতায় ৩০ জনের বেশি রাখা যায় না।', 'A ledger holds at most 30 people.'],
  INVITATION_INVALID: ['এই আমন্ত্রণ আর কাজ করে না। যিনি পাঠিয়েছেন তাঁর কাছে নতুন লিংক চান।', 'This invitation no longer works. Ask the sender for a new link.'],
  ALREADY_PARTICIPANT: ['আপনি এই খাতায় আগেই আছেন।', 'You are already in this ledger.'],
  TOUR_LEDGER_USES_TOUR_MEMBERSHIP: ['ট্যুরের খাতায় মানুষ যোগ হয় ট্যুরের মাধ্যমে।', 'People join a tour ledger through the tour.'],
  MODULE_LOCKED: ['ট্যুর নিশ্চিত হলে খাতা খুলবে।', 'Opens when the tour is confirmed.'],
  DUPLICATE_CLIENT_ID: ['এই এন্ট্রি আগে অন্যভাবে পাঠানো হয়েছিল।', 'This entry was sent before with different details.'],
  INVALID_TRANSITION: ['এই অবস্থায় এটি আর করা যায় না।', 'This can no longer be done in its current state.'],
  EMAIL_NOT_VERIFIED: ['খাতা খুলতে আগে ইমেইল নিশ্চিত করুন।', 'Confirm your email address before creating a ledger.'],
  CSRF_INVALID: ['পাতাটি নতুন করে খুলে আবার চেষ্টা করুন।', 'Reload the page and try again.'],
  RATE_LIMITED: ['খুব দ্রুত চেষ্টা হচ্ছে; একটু পরে আবার করুন।', 'Too many tries; wait a moment and try again.'],
};

export function fieldMessage(t: T, code: string): string {
  const text = FIELD_CODES[code];
  return text ? t(text[0], text[1]) : t('এই ঘরটি ঠিক করুন।', 'Please correct this field.');
}

/** A message for any error a ledger action can raise (server, network or local input). */
export function ledgerError(t: T, error: unknown): string {
  if (error instanceof InputError) return fieldMessage(t, error.code);
  if (error instanceof ApiError) {
    if (error.status === 0) return t('সংযোগ নেই। ইন্টারনেট ফিরলে আবার চেষ্টা করুন।', 'No connection. Try again when you are back online.');
    if (error.code === 'VALIDATION_FAILED' && error.fieldErrors.length) return fieldMessage(t, error.fieldErrors[0].code);
    const text = ERROR_CODES[error.code];
    if (text) return t(text[0], text[1]);
    return error.message || t('কিছু একটা ভুল হয়েছে।', 'Something went wrong.');
  }
  return t('কিছু একটা ভুল হয়েছে।', 'Something went wrong.');
}

/** A short, plain description of a feed event for the activity list. */
export function activityText(t: T, kind: string): string {
  const map: Record<string, readonly [string, string]> = {
    'ledger.created': ['খাতা খোলা হয়েছে', 'Ledger created'], 'ledger.migrated': ['পুরোনো বাজেট থেকে আনা হয়েছে', 'Moved from the old budget'],
    'expense.created': ['খরচ যোগ হয়েছে', 'Expense added'], 'expense.edited': ['খরচ বদলেছে', 'Expense changed'],
    'expense.deleted': ['খরচ মুছেছে', 'Expense deleted'], 'expense.restored': ['খরচ ফিরিয়েছে', 'Expense restored'],
    'expense.corrected': ['সংশোধন প্রয়োগ হয়েছে', 'Correction applied'], 'expense.flagged': ['খরচে প্রশ্ন তোলা হয়েছে', 'Expense flagged'],
    'settlement.recorded': ['পরিশোধ লেখা হয়েছে', 'Payment recorded'], 'settlement.confirmed': ['পরিশোধ নিশ্চিত', 'Payment confirmed'],
    'settlement.rejected': ['পরিশোধ পাওয়া যায়নি বলা হয়েছে', 'Payment marked not received'], 'settlement.voided': ['পরিশোধ বাতিল', 'Payment cancelled'],
    'correction.requested': ['সংশোধনের অনুরোধ', 'Correction requested'], 'participant.joined': ['কেউ যোগ দিয়েছেন', 'Someone joined'],
    'participant.left': ['কেউ চলে গেছেন', 'Someone left'], 'ledger.closed': ['খাতা বন্ধ', 'Ledger closed'], 'ledger.reopened': ['খাতা আবার খোলা', 'Ledger reopened'],
    'plan.changed': ['বাজেট বদলেছে', 'Budget changed'],
  };
  const text = map[kind];
  return text ? t(text[0], text[1]) : kind;
}
