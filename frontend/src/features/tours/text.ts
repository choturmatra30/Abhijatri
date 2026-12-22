/** Words for the Tours screens. Every code the server sends is shown as a sentence, never as the code (#148). */

export type Pair = readonly [bn: string, en: string];

/** Why a join request can't be sent (backend app/tours/service.py `request_blockers`, spec 8.2). Who blocked whom is never told. */
export const REQUEST_BLOCKER: Record<string, Pair> = {
  RECRUITMENT_CLOSED: ['এই ট্যুরে এখন নতুন সদস্য নেওয়া হচ্ছে না।', 'This tour is not taking new members right now.'],
  TOUR_FULL: ['এই ট্যুরের সব আসন পূর্ণ।', 'This tour is full.'],
  DEADLINE_PASSED: ['যোগ দেওয়ার অনুরোধের শেষ সময় পেরিয়ে গেছে।', 'The deadline for join requests has passed.'],
  REQUEST_NOT_ALLOWED: [
    'আপনি এই ট্যুরে যোগ দেওয়ার অনুরোধ পাঠাতে পারবেন না। শুধু আমন্ত্রণের ট্যুরে কোড লাগে, আর যিনি ট্যুর ছেড়েছেন বা যাঁকে সরানো হয়েছে, তিনি আবার যোগ দিতে পারেন না।',
    "You can't ask to join this tour. Invite-only tours need their code, and someone who left or was removed can't join again.",
  ],
  POLICY_NOT_MET: ['এই ট্যুরের দলের শর্ত আপনার সঙ্গে মেলে না।', "This tour's group rules don't match your profile."],
  ALREADY_MEMBER: ['আপনি ইতিমধ্যে এই ট্যুরের সদস্য।', 'You are already a member of this tour.'],
  DATE_OVERLAP: ['এই তারিখে আপনার আরেকটি ট্যুর আছে।', 'You already have a tour on these dates.'],
  REQUEST_COOLDOWN: ['আপনার আগের অনুরোধ ফিরিয়ে দেওয়া হয়েছে; ৭ দিন পর আবার চেষ্টা করুন।', 'Your last request was declined; you can ask again after 7 days.'],
};

export const blockerText = (code: string, t: (bn: string, en: string) => string): string => {
  const pair = REQUEST_BLOCKER[code];
  return pair ? t(pair[0], pair[1]) : t('এখন যোগ দেওয়ার অনুরোধ পাঠানো যাবে না।', "A join request can't be sent right now.");
};
