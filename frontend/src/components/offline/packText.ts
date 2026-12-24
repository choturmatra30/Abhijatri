import type { Language } from '../../types';
import type { DownloadFailure } from '../../offline/packs';
import { formatNumber } from '../../utils/format';

type Pair = [bn: string, en: string];

/** Why a download failed, in words the traveller can act on (Offline-Frontend-Guideline 5.7). */
export const FAILURE_TEXT: Record<DownloadFailure, Pair> = {
  network: ['সংযোগ নেই। সংযোগ ফিরলে আবার চেষ্টা করুন।', 'No connection. Try again when you are back online.'],
  timeout: ['সার্ভার সময়মতো উত্তর দেয়নি। একটু পরে আবার চেষ্টা করুন।', 'The server did not answer in time. Try again in a moment.'],
  integrity: ['ডাউনলোড করা ফাইল যাচাইয়ে মেলেনি, তাই সংরক্ষণ করা হয়নি।', 'The downloaded file failed its check, so it was not saved.'],
  format: ['প্যাকটি এই অ্যাপের সংস্করণে খোলা যায় না। অ্যাপ হালনাগাদ করুন।', 'This pack cannot be opened by this version of the app. Update the app.'],
  superseded: ['এইমাত্র নতুন সংস্করণ তৈরি হচ্ছে। এক মিনিট পরে আবার চেষ্টা করুন।', 'A new version is being prepared. Try again in a minute.'],
  not_found: ['গন্তব্যটি আর প্রকাশিত নেই।', 'This destination is no longer published.'],
  withdrawn: ['গন্তব্যটি প্রত্যাহার করা হয়েছে।', 'This destination has been withdrawn.'],
  rate_limited: ['অনেকবার চেষ্টা হয়েছে। একটু পরে আবার চেষ্টা করুন।', 'Too many attempts. Try again a little later.'],
  server: ['সার্ভারে সমস্যা হয়েছে। পরে আবার চেষ্টা করুন।', 'The server had a problem. Try again later.'],
  quota: ['ডিভাইসের জায়গা পূর্ণ। কিছু জায়গা খালি করে আবার চেষ্টা করুন।', 'Storage is full. Free some space and try again.'],
  unavailable: ['এই ব্রাউজারে সংরক্ষণ করা যাচ্ছে না (যেমন প্রাইভেট উইন্ডো)।', 'Saving is not available in this browser (for example a private window).'],
  cancelled: ['বাতিল করা হয়েছে।', 'Cancelled.'],
};

/**
 * #303: a pack is data; the app reopens without internet only once its service worker is ready (offline/appShellReady).
 * What a saved pack's row says, and the notice above the packs, while that is not the case.
 */
export const SHELL_TEXT = {
  rowInstalling: ['সংরক্ষিত · অফলাইন প্রস্তুতি চলছে…', 'Saved · finishing offline setup…'],
  rowNotOffline: ['সংরক্ষিত · অ্যাপ এখনো অফলাইনে খোলে না', 'Saved · the app does not open offline yet'],
  installing: [
    'অ্যাপটি ইন্টারনেট ছাড়া খোলার জন্য প্রস্তুত হচ্ছে। সংরক্ষিত প্যাকে "প্রস্তুত" না দেখা পর্যন্ত সংযোগ রাখুন।',
    'Getting the app ready to open without internet. Stay connected until your saved packs say Ready.',
  ],
  failedOnline: [
    'অ্যাপটি অফলাইনের জন্য প্রস্তুত হতে পারেনি, তাই ইন্টারনেট ছাড়া না-ও খুলতে পারে। সংযোগ রেখে আবার চেষ্টা করুন।',
    "The app could not finish getting ready for offline use, so it may not open without internet. Stay connected and try again.",
  ],
  failedOffline: [
    'অ্যাপটি অফলাইনের জন্য প্রস্তুত হতে পারেনি, তাই এই ট্যাব বন্ধ করলে ইন্টারনেট ছাড়া না-ও খুলতে পারে। সংযোগ ফিরলে আবার চেষ্টা করুন।',
    'The app could not finish getting ready for offline use, so it may not open without internet once this tab is closed. Try again when you are back online.',
  ],
  unsupported: [
    'এই ব্রাউজারে (যেমন প্রাইভেট উইন্ডোতে) অ্যাপটি ইন্টারনেট ছাড়া খোলে না। সংরক্ষিত প্যাক দেখা যাবে শুধু এই ট্যাব খোলা থাকলে।',
    'This browser (for example a private window) cannot open the app without internet. Saved packs show only while this tab stays open.',
  ],
  done: [
    'অফলাইন প্রস্তুতি শেষ: অ্যাপ ও সংরক্ষিত প্যাক এখন ইন্টারনেট ছাড়াই খোলে।',
    'Offline setup finished: the app and your saved packs now open without internet.',
  ],
} satisfies Record<string, Pair>;

/** #299: a pack's photos, apart from its text (offline/packManager: PackPhotos). */
export const PHOTO_TEXT = {
  rowSaving: ['সংরক্ষিত · ছবি সংরক্ষণ হচ্ছে…', 'Saved · saving photos…'],
  savePhotos: ['ছবি সংরক্ষণ করুন', 'Save photos'],
} satisfies Record<string, Pair>;

/** "Saved · 3 of 9 photos missing". */
export function photosMissingText(missing: number, total: number): Pair {
  return [
    `সংরক্ষিত · ${formatNumber(total, 'bn')}টির মধ্যে ${formatNumber(missing, 'bn')}টি ছবি নেই`,
    `Saved · ${missing} of ${total} photo${total === 1 ? '' : 's'} missing`,
  ];
}

/** Under the row: the guide still opens; what happens to the missing photos. */
export function photosMissingNote(online: boolean): Pair {
  return online
    ? ['গাইড ইন্টারনেট ছাড়াই খোলে, কিন্তু কিছু ছবি সংরক্ষিত হয়নি। ছবিগুলো আবার সংরক্ষণ করুন।', 'The guide opens without internet, but some photos were not saved. Save them again.']
    : ['গাইড ইন্টারনেট ছাড়াই খোলে; যে ছবিগুলো সংরক্ষিত হয়নি সেগুলো সংযোগ ফিরলে দেখা যাবে।', 'The guide opens without internet; the photos that were not saved show when you are back online.'];
}

/** "12 KB" / "১২ কেবি"; never below 1. */
export function formatSize(bytes: number, language: Language): string {
  const kb = Math.max(1, Math.round(bytes / 1024));
  if (kb >= 1024) return language === 'bn' ? `${formatNumber(kb / 1024, 'bn', 1)} এমবি` : `${formatNumber(kb / 1024, 'en', 1)} MB`;
  return language === 'bn' ? `${formatNumber(kb, 'bn')} কেবি` : `${kb} KB`;
}
