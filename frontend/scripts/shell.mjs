// What the service worker stores as the app shell (precache), shared by vite.config.ts and
// scripts/check-performance.mjs so the budget is measured on exactly what is stored (#156, PF 19.3: 1 MiB; 1,032 KiB since #233, Decisions.md).

/**
 * Pages and panels that do nothing without the server (sign-in, verification, community, tours, review edits,
 * receipts, account requests, sharing trip costs, reviews of a place) and the map library are left out of the precache. The service worker stores each one the first
 * time it is loaded (src/sw.ts, "Code loaded later"), so a page opened once online opens offline too. The map
 * is in this list because a map works offline only for areas viewed online, and viewing one loads the library.
 * scripts/check-performance.mjs fails the build if a stored file needs one of these to start.
 */
export const ONLINE_ONLY_CHUNKS = [
  'assets/leaflet-*',
  'assets/VerificationPage-*',
  'assets/Community*',
  // The community item menu is shared only by the community pages above (#181 left the shell at 1,034 KiB).
  'assets/useItemMenu-*',
  'assets/ToursPage-*',
  'assets/ReviewEditPage-*',
  'assets/NotificationsPage-*',
  'assets/ReviewDetailPage-*',
  'assets/MyReviewsPage-*',
  'assets/AppealsPage-*',
  'assets/TakedownPage-*',
  'assets/AccountDeletionPage-*',
  'assets/MyReportsPage-*',
  'assets/RegisterPage-*',
  'assets/SignInPage-*',
  'assets/ResetPasswordPage-*',
  'assets/ForgotPasswordPage-*',
  'assets/VerifyEmailPage-*',
  // Checking a review with its receipt, and the forms it shares with ReviewEditPage and TakedownPage.
  'assets/ReviewReceiptPage-*',
  'assets/ReviewEditForm-*',
  'assets/RemovalRequestForm-*',
  // Reviews and photos of a place (#268) and sharing a trip's costs (#267).
  'assets/PlaceReviews-*',
  'assets/QuickCostPage-*',
  'assets/PostTripPanel-*',
  'assets/TripChoices-*',
  // The community texts and requests, shared by the community pages and AccountDeletionPage above.
  'assets/text-*',
];

/**
 * Code the first download must not carry (#233): parts of the guide that load when they near the screen, and
 * pages that load when first opened (Frontend-Implemented 5i). They are still stored for offline use where the
 * list above allows, but check-performance.mjs fails if the first download ever imports one of them.
 */
export const DEFERRED_CHUNKS = [
  'assets/PlanCostCard-*',
  'assets/ReviewFeedSection-*',
  'assets/leaflet-*',
  'assets/EntryLayout-*',
  'assets/GuestEntryPage-*',
  'assets/OverviewPage-*',
  'assets/DestinationsPage-*',
  // #262: the ledger and tour chat stores, loaded when a member is known or signs out (SessionContext).
  'assets/offlineStore-*',
  'assets/tourChat-*',
];

export const SHELL_GLOB = {
  globPatterns: ['**/*.{js,css,html,woff2}', 'icons/apple-touch-icon-180.png'],
  globIgnores: ['images/**', 'fonts/**', 'destinations/**', ...ONLINE_ONLY_CHUNKS],
};

/** The manifest icons vite-plugin-pwa adds to the precache itself (includeManifestIcons). */
export const MANIFEST_ICONS = ['icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png'];
