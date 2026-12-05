# M1 Frontend UI Issues Tracker

**Audit date:** 5 December 2026  
**Branch:** `abd`  
**Scope:** M1 public PWA (`frontend/src`) and Vercel deployment/CSP headers (`frontend/vercel.json`). Excludes post-M1 placeholder pages (`PlannerPage`, `SavedTripsPage`, `ToursPage`) and the dev-only diagnostic route (`HealthCheckPage`).  
**Related docs:** `Docs/Frontend-Implemented.md`, `Docs/UI-Architecture.md`, `Docs/Design.md`, `Docs/Security.md`.

---

## Progress Summary

| Severity | Open | Fixed | Total |
|---|---:|---:|---:|
| High (`M1-01`–`M1-24`) | 0 | 24 | 24 |
| Medium (`M1-25`–`M1-47`) | 17 | 6 | 23 |
| Low (`M1-48`–`M1-55`) | 8 | 0 | 8 |
| **Total** | **25** | **30** | **55** |

**Legend:** `[ ]` Open · `[~]` In progress · `[x]` Fixed & verified

---

## Master Tracking Checklist

| Status | ID | Severity | Area | Summary | Primary Files | Commit / Notes |
|---|---|---|---|---|---|---|
| [x] | M1-01 | High | Security / Headers | `Permissions-Policy: camera=()` blocks verification selfie camera | `frontend/vercel.json`, `frontend/src/pages/VerificationPage.tsx` | `camera=(self)`; microphone, payment, geolocation still blocked |
| [x] | M1-02 | High | Security / CSP | `style-src-elem 'self'` blocks Radix Dialog scroll-lock `<style>` injection | `frontend/vercel.json`, `frontend/src/components/ui/dialog.tsx` | Native `<dialog>`; no injected `<style>` |
| [x] | M1-03 | High | Verification | Verification submission omits Turnstile widget and `turnstileToken` | `frontend/src/pages/VerificationPage.tsx`, `frontend/src/api/account.ts` | Widget + token on submit; fresh challenge per attempt |
| [x] | M1-04 | High | Verification | Verification renewal (`renewal_due`) flow is unreachable | `frontend/src/pages/VerificationPage.tsx` | Renewal notice + button on the Verified Member screen |
| [x] | M1-05 | High | Verification | Wizard never hydrates saved draft data into form inputs | `frontend/src/pages/VerificationPage.tsx` | Form filled from the saved case, once per case |
| [x] | M1-06 | High | Verification | Passport "Continue" enters forbidden `student` step & exposes non-required steps | `frontend/src/pages/VerificationPage.tsx` | Steps limited to what the server allows; Continue uses them |
| [x] | M1-07 | High | Verification | Emergency Contact step skipped by auto-advance, omitted on Review, and drops partial input | `frontend/src/pages/VerificationPage.tsx` | Offered before Review, listed in Review, partial input kept |
| [x] | M1-08 | High | Verification | Language toggle refetches & resets wizard step; polling never refreshes `SessionContext` | `frontend/src/pages/VerificationPage.tsx`, `frontend/src/context/LanguageContext.tsx` | No refetch on language switch; session refreshed on approval |
| [x] | M1-09 | High | Auth / Session | `SessionContext` auth races (`signIn`, `refresh` vs `signOut`, expired-session `signOut`) | `frontend/src/context/SessionContext.tsx` | Generation counter; sign-in sets ready; quiet sign-out |
| [x] | M1-10 | High | Auth / Routing | `SignInPage` self-redirect / stuck `"Please wait…"` loop & lost return URL / `?next=` | `frontend/src/pages/SignInPage.tsx`, `frontend/src/components/common/SignInLink.tsx` | Safe return path (state.from, ?next=); never an account page |
| [x] | M1-11 | High | Auth / Reset | `ResetPasswordPage` leaves stale member session in `SessionContext` | `frontend/src/pages/ResetPasswordPage.tsx` | Session re-read after reset |
| [x] | M1-12 | High | Offline / Destinations | `AdvisoriesPanel` bypasses offline packs via network-only `getDestination()` | `frontend/src/components/destination/AdvisoriesPanel.tsx` | Uses loadDestination (pack-aware) |
| [x] | M1-13 | High | Bilingual / Mobile | Mobile landing (`/`) hides Language & Theme toggles off-screen (violates L1) | `frontend/src/components/layout/EntryLayout.tsx` | Switches on the phone hero |
| [x] | M1-14 | High | Layout / Mobile | `NotificationBell` dropdown & flash toast clip off left edge on 360–390px viewports | `frontend/src/components/layout/NotificationBell.tsx`, `frontend/src/components/layout/Navbar.tsx` | Pinned to the screen below sm |
| [x] | M1-15 | High | Layout / A11y | Closed mobile `Sidebar` stays keyboard-focusable off-screen, lacks Escape/focus, clips without scroll | `frontend/src/components/layout/Sidebar.tsx` | Inert when closed; Escape, focus, scroll |
| [x] | M1-16 | High | Offline Packs | `OfflinePacksPage` `SaveDestinations` swallows loading/error/retry while empty state points below | `frontend/src/pages/OfflinePacksPage.tsx` | Loading, error and Try again shown |
| [x] | M1-17 | High | Drafts | Rapid destination switching silently overwrites saved draft onto wrong destination | `frontend/src/hooks/useReviewDraft.ts` | Autosave waits for the draft lookup |
| [x] | M1-18 | High | Drafts | `SavedDrafts` hides Export/warning for 1 draft, omits active draft from Export, "Clear all" deletes active draft | `frontend/src/pages/ReviewsPage.tsx`, `frontend/src/components/reviews/SavedDrafts.tsx` | All drafts in Export/Clear all; bar under form |
| [x] | M1-19 | High | Reviews / Edit | Guest edit version-conflict "Reload" never clears conflict or closes non-editable form | `frontend/src/components/reviews/ReceiptStatusPanel.tsx`, `frontend/src/components/reviews/ReviewEditForm.tsx` | Reload clears conflict; closes if not editable |
| [x] | M1-20 | High | Reviews / Media | `ReviewEditPage` leaks `newMedia`/notices across `:id`; `ReviewPhotos.addFiles` uses stale closure; edit Save drops pending media | `frontend/src/pages/ReviewEditPage.tsx`, `frontend/src/components/reviews/ReviewPhotos.tsx` | Keyed by id; latest list; locked upload; save guard |
| [x] | M1-21 | High | Reviews / Feed | `ReviewFeedSection` leaks items/filters across destination changes & traps offline users | `frontend/src/components/reviews/ReviewFeedSection.tsx` | Show more cancellable; reset per destination; no filters offline |
| [x] | M1-22 | High | Notifications | `NotificationsPage` races, unhandled `markAllRead`, Unread tab keeps read items, external links & bell out of sync, Email prefs spins on error | `frontend/src/pages/NotificationsPage.tsx` | Load guard, safe mark-all, unread tab, bell sync, prefs error |
| [x] | M1-23 | High | Bilingual / i18n | Raw English backend enum identifiers & strings rendered in Bangla UI | `AppealsPage.tsx`, `ReviewDetailPage.tsx`, `ReviewEditPage.tsx`, `MyReviewsPage.tsx`, `dialog.tsx` | Codes shown as words in both languages |
| [x] | M1-24 | High | Accessibility | Broken `role="radiogroup"` keyboard nav on stars; `ReceiptStatusPanel` live-region spam | `frontend/src/components/reviews/CategoryRatings.tsx`, `frontend/src/components/reviews/ReceiptStatusPanel.tsx` | Roving stars with arrow keys; one live line |
| [x] | M1-25 | Medium | Contrast | WCAG AA contrast failures across dark and light modes | `VerificationPage.tsx`, `NotificationBell.tsx`, `RatingSummary.tsx`, `ReviewFeedSection.tsx` | Theme pairs that pass AA |
| [x] | M1-26 | Medium | Bilingual / Typography | Latin digits in Bangla mode & `.font-en` stripping Bangla font on dates/counters | 14 files across `components/`, `pages/` | Bangla numerals; .font-en only on Latin codes |
| [x] | M1-27 | Medium | Bilingual / A11y | Fallback bilingual content via `pick()` lacks fallback `lang` attribute (L5) | `frontend/src/utils/format.ts` & callers | pickLang() tags fallback text |
| [x] | M1-28 | Medium | Bilingual / Typography | Missing `lang` attribute on user review title/body (`ReviewDetailPage`, `MyReviewsPage`) | `frontend/src/pages/ReviewDetailPage.tsx`, `frontend/src/pages/MyReviewsPage.tsx` | lang from the review's language |
| [x] | M1-29 | Medium | Reviews / i18n | Hardcoded review enum labels instead of server `/review-parameters` | `GuestReviewForm.tsx`, `ReviewEditForm.tsx`, `ReviewDetailPage.tsx` | Choices from /review-parameters |
| [x] | M1-30 | Medium | Layout / A11y | `Navbar` overflows horizontally at 420–455px for signed-in members & empty `role="status"` live region | `frontend/src/components/layout/Navbar.tsx` | Fits from 360 px; live region with text |
| [ ] | M1-31 | Medium | Destinations | `OverviewPage` hides Community Rating completely when destination has no local photo | `frontend/src/pages/OverviewPage.tsx` | |
| [ ] | M1-32 | Medium | Destinations / Boot | `DestinationDetailPage` renders no `<h1>` on 404/error/offline-uncached views, stalling `BootCurtain` 2.5s | `frontend/src/pages/DestinationDetailPage.tsx`, `frontend/src/components/common/BootCurtain.tsx` | |
| [ ] | M1-33 | Medium | Map / i18n | `DestinationMap` shows English Leaflet zoom controls in Bangla mode & never resets `failed` | `frontend/src/components/destination/DestinationMap.tsx` | |
| [ ] | M1-34 | Medium | Offline Packs | `PackRow` lacks Cancel during update; `PackDownloadButton` retains stale `size` | `frontend/src/pages/OfflinePacksPage.tsx`, `frontend/src/components/offline/PackDownloadButton.tsx` | |
| [ ] | M1-35 | Medium | Notifications | `NotificationBell` unhandled `markAllRead`, stale state on sign-out, no Escape, invalid `aria-label` on `<span>` | `frontend/src/components/layout/NotificationBell.tsx` | |
| [ ] | M1-36 | Medium | Verification | Flash of red "Verify email first", English-only districts/institution summary, `CameraCapture` stream leak + sticky error | `frontend/src/pages/VerificationPage.tsx` | |
| [ ] | M1-37 | Medium | Reports | `MyReportsPage` double-click duplicates rows, load-more error wipes list, no loading on retry/account switch | `frontend/src/pages/MyReportsPage.tsx` | |
| [ ] | M1-38 | Medium | Reviews / Account | `MyReviewsPage` & `ReviewDetailPage` `loadMore` race, invalid Appeal links, refetch on BN/EN toggle, stale `:id` state | `frontend/src/pages/MyReviewsPage.tsx`, `frontend/src/pages/ReviewDetailPage.tsx` | |
| [ ] | M1-39 | Medium | Drafts | Second draft for same destination (offline pending + existing member draft) permanently unopenable | `SavedDrafts.tsx`, `GuestReviewForm.tsx`, `useReviewDraft.ts` | |
| [ ] | M1-40 | Medium | Reviews / Guest | Guest withdrawal does not refresh version on `REVIEW_VERSION_CONFLICT` | `frontend/src/components/reviews/ReceiptStatusPanel.tsx` | |
| [ ] | M1-41 | Medium | Reviews / Forms | Turnstile `failed`/spent-token bugs & stale error/URL state on form reset/Cancel | `TurnstileWidget.tsx`, `GuestReviewForm.tsx`, `ReportReview.tsx`, `RemovalRequestForm.tsx` | |
| [ ] | M1-42 | Medium | Error Handling | `accountErrorMessage` & verification field maps hide specific localized server errors | `AccountUi.tsx`, `AppealsPage.tsx`, `NotificationsPage.tsx`, `RegisterPage.tsx`, `VerificationPage.tsx` | |
| [ ] | M1-43 | Medium | Appeals | `AppealsPage` code-point counter vs UTF-16 disabled check mismatch, refetches on BN/EN toggle, lacks loading/retry UI | `frontend/src/pages/AppealsPage.tsx` | |
| [ ] | M1-44 | Medium | Auth / Email | `SignInPage`/`RegisterPage` resend lacks busy guard & keeps stale errors; `VerifyEmailPage` `started` ref & language bugs | `SignInPage.tsx`, `RegisterPage.tsx`, `VerifyEmailPage.tsx` | |
| [ ] | M1-45 | Medium | Auth / A11y | `GuestEntryPage` `autoFocus` stolen by `EntryLayout` 450ms timer; error omits `role="alert"` | `frontend/src/pages/GuestEntryPage.tsx`, `frontend/src/components/layout/EntryLayout.tsx` | |
| [ ] | M1-46 | Medium | Touch Targets | Interactive buttons/links below 44×44px minimum across destination CTAs, dialogs, reviews & account pages | Multiple files | |
| [ ] | M1-47 | Medium | Accessibility | Silent error-focus no-ops, missing `aria-invalid`/`aria-describedby`, dangling hint ID, unlabeled `tablist`/`fieldset`, `<p aria-label>` | `ReviewEditForm.tsx`, `GuestReviewForm.tsx`, `ReceiptStatusPanel.tsx`, `ReportReview.tsx`, `ReviewPhotos.tsx`, `AccountUi.tsx`, `NotificationsPage.tsx`, `MyReviewsPage.tsx`, `VerificationPage.tsx` | |
| [ ] | M1-48 | Low | Layout / Mobile | `EntryLayout` `#entry-hero` clips on short viewports / 200% zoom without scroll | `frontend/src/components/layout/EntryLayout.tsx` | |
| [ ] | M1-49 | Low | Destinations / i18n | `DestinationBanner` unused `pb-16` on mobile detail page & reversed Bangla `sr-only` word order | `frontend/src/components/destination/DestinationBanner.tsx`, `frontend/src/pages/OverviewPage.tsx` | |
| [ ] | M1-50 | Low | Layout / A11y | `Sidebar` primary `<nav>` lacks `aria-label` when multiple `<nav>` landmarks exist | `frontend/src/components/layout/Sidebar.tsx` | |
| [ ] | M1-51 | Low | Terminology | `RatingSummary` Bangla term deviates from fixed term in `UI-Architecture.md` §1.1 | `frontend/src/components/destination/RatingSummary.tsx` | |
| [ ] | M1-52 | Low | Bilingual / Copy | `RegisterPage` English confirmation omits anti-enumeration qualifier present in Bangla | `frontend/src/pages/RegisterPage.tsx` | |
| [ ] | M1-53 | Low | Theme | `ThemeContext` rapid view-transition toggle race & unhandled `transition.finished` rejection | `frontend/src/context/ThemeContext.tsx` | |
| [ ] | M1-54 | Low | Auth / Reset | `ResetPasswordPage` ignores GoTrue `WEAK` password error; `VerifyEmailPage` `XCircle` misses dark-mode color | `frontend/src/pages/ResetPasswordPage.tsx`, `frontend/src/pages/VerifyEmailPage.tsx` | |
| [ ] | M1-55 | Low | Reviews / Polish | Upload progress `0/1` off-by-one; wrong photo index after video; no `onError` fallback for expired signed URLs | `ReviewEditPage.tsx`, `ReviewPhotos.tsx`, `ReviewMediaGallery.tsx` | |

---

## Section 1: High Severity (`M1-01` – `M1-24`)

### `[x]` M1-01 — `Permissions-Policy: camera=()` blocks Verification selfie camera in production
- **Where:** `frontend/vercel.json:37`, `frontend/src/pages/VerificationPage.tsx:81-93`
- **Detail:** `vercel.json` sends `Permissions-Policy: camera=(), microphone=(), payment=(), geolocation=()`, while `CameraCapture` calls `navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false })` on the selfie step.
- **Impact:** Production deploys reject camera access even for same-origin verification selfies (`camera=(self)` is needed).
- **Fix (5 Dec 2026):** `vercel.json` now sends `camera=(self)`: only this site may use the camera, no embedded frame can. Microphone, payment and geolocation stay blocked (`CameraCapture` asks for video only, `audio: false`).

### `[x]` M1-02 — `style-src-elem 'self'` blocks Radix Dialog's `react-remove-scroll` `<style>` injection
- **Where:** `frontend/vercel.json:40`, `frontend/src/components/ui/dialog.tsx`
- **Detail:** `@radix-ui/react-dialog` (`react-remove-scroll`) dynamically injects a `<style>` element into `<head>` via `document.createElement('style')` when dialogs open (`OfflinePacksPage`, `SavedDrafts`, `SignOutDraftsDialog`). `vercel.json` enforces `style-src-elem 'self'` without `'unsafe-inline'`.
- **Impact:** Production CSP blocks the scroll-lock stylesheet injection and logs CSP errors when opening confirmation/export dialogs.
- **Fix (5 Dec 2026):** `components/ui/dialog.tsx` is rebuilt on the browser's native modal `<dialog>` with the same API, so the four users are unchanged. The browser makes the page inert and traps focus; Escape and a backdrop click close it; focus returns to the opener; a `global.css` rule (`html:has(dialog:modal) { overflow: hidden }`) stops background scrolling. No `<style>` is injected, so `style-src-elem 'self'` stays strict, and `react-remove-scroll` is no longer in the build. Checked in Chrome on the Delete draft dialog: 0 `<style>` elements added on open, modal with its title as its name, page scroll locked, Escape / backdrop / Cancel close it and focus returns to the button, Delete still deletes.

### `[x]` M1-03 — Verification submission always fails in production when Turnstile is enabled
- **Where:** `frontend/src/pages/VerificationPage.tsx:465`, `frontend/src/api/account.ts:39-42` (`backend/app/verification/routes.py:187`)
- **Detail:** `VerificationPage` never renders `<TurnstileWidget action="verification_submit" />` and never passes a `turnstileToken` argument to `submitVerification(current.id, declaration)`.
- **Impact:** Whenever `TURNSTILE_ENABLED=true`, every verification submission fails with `403 CHALLENGE_FAILED`.
- **Fix (5 Dec 2026):** the review step renders `<TurnstileWidget action="verification_submit" />` (the action the backend checks) when a site key is configured; "Submit application" stays disabled until a token arrives and passes it to `submitVerification`. Tokens are single-use, so each attempt clears it and loads a fresh challenge. "Submit clarification" (`/respond`) needs no token and shows no widget. New test: the token reaches the request body (`api/account.test.ts`). Not checked in a browser (needs a member with an open case and a Turnstile key).

### `[x]` M1-04 — Verification renewal (`renewal_due`) flow is unreachable
- **Where:** `frontend/src/pages/VerificationPage.tsx:249-254` vs `289` (`backend/app/verification/service.py:1072`)
- **Detail:** The backend sets `verified_member: true` for both `active` and `renewal_due` states. Line 249 (`if (data?.verified_member && (!current || !OPEN.has(current.state)))`) returns early to *"You are a Verified Member"* before the renewal button on line 289 (`requestVerification(data?.verification?.state === 'renewal_due' ? 'renewal' : 'initial')`) can ever render.
- **Impact:** Members in `renewal_due` cannot initiate verification renewal.
- **Fix (5 Dec 2026):** the Verified Member screen itself now offers renewal when `verification.state` is `renewal_due`: a notice with the due date (`renewal_due_at`, shown as a date in Dhaka time), any cooldown, and a "Start renewal" button that calls `requestVerification('renewal')` under the same email-verified / cooldown / restriction rules as "Start application". Once the renewal draft exists the page shows the renewal steps (eligibility, document, selfie). Checked in headless Chrome with a stand-in API answering `renewal_due`: notice "due for renewal (10 Dec 2026)" and the button shown; pressing it sent `POST /verifications {"purpose":"renewal"}`.

### `[x]` M1-05 — Verification wizard never hydrates saved draft data into form inputs
- **Where:** `frontend/src/pages/VerificationPage.tsx:188-207`
- **Detail:** State hooks (`personal`, `doc`, `student`, `emergency`, `ages`, `consents`) initialize to empty/default strings and `load()` calls `setData(mine)` without populating form inputs from `mine.case` or `mine.emergency_contact`.
- **Impact:** Reloading or reopening a draft / `needs_clarification` case shows blank fields and resets selects to defaults (`doc_type: 'NID'`, `gender: 'FEMALE'`, `occupation: 'EMPLOYED'`). For a saved `PASSPORT` or `DRIVING_LICENCE`, the expiry field and Passport "Continue" button vanish while an invalid `DOC_BACK` picker appears (backend rejects with `NOT_NEEDED`).
- **Fix (5 Dec 2026):** `load()` fills the form from the saved case once per case (`hydrate`): personal details, document type and expiry, student institution and study end, the emergency contact, and both eligibility boxes when that step is done. Only once per case, so the reload after each save never overwrites what is being typed. The full document and phone numbers are not returned by the API (last four digits only), so the document number stays empty with the hint "Saved, ending 4321; enter the full number only to change it". Checked in headless Chrome with a stand-in draft (passport, expiry 2030-05-31): every saved field showed, the expiry field was present and no back-of-document picker appeared.

### `[x]` M1-06 — Passport "Continue" enters forbidden `student` step & `visibleSteps` exposes non-required steps
- **Where:** `frontend/src/pages/VerificationPage.tsx:293, 388, 417`
- **Detail:** On Passport upload, line 388 runs `setStep(step + 1)` from index `3` (`document`) straight to index `4` (`student`), even when `'student'` is omitted from `visibleSteps` (for non-students or renewals). Similarly, line 417 advances `student` to `selfie` even for `student_update` cases (`required_steps: ['eligibility', 'student']`), and `visibleSteps` still renders non-required steps (`personal`, `phone`, `document`, `selfie`, `emergency`).
- **Impact:** Submitting those unpermitted steps fails with `422 TRANSITION_NOT_ALLOWED`.
- **Fix (5 Dec 2026):** the wizard shows only the steps the server lets the case save (`_editable` in `backend/app/verification/service.py`): for a draft its `required_steps` plus the optional emergency contact, for `needs_clarification` only `clarification_steps`; then Review. Both "Continue" buttons (passport, student card) use `goNext`, which moves to the next of those steps; a stale step index falls back to the first usable step, and the step list marks the active step by key. Checked in headless Chrome with stand-in drafts: initial non-student — Eligibility, Personal, Phone, Document, Selfie, Emergency, Review, and the passport "Continue" went from Document to Live selfie (no Student step); renewal — Eligibility, Document, Selfie, Emergency, Review; student update — Eligibility, Student, Emergency, Review.

### `[x]` M1-07 — Emergency Contact step skipped by auto-advance, omitted from Review, and drops partial input
- **Where:** `frontend/src/pages/VerificationPage.tsx:203-206, 439, 445-454`
- **Detail:** `'emergency'` is never in `current.required_steps` (and `steps.emergency` starts `true`). Auto-advance (`STEPS.findIndex(... required_steps.includes(item.key) && !steps[item.key])`) jumps from Selfie straight to Review (`step 7`), and Review iterates only `current.required_steps` (making line 454 dead code). Additionally, line 439 (`emergency.name ? emergency : { skip: true }`) silently discards `relationship`/`phone` if `name` is empty.
- **Impact:** Applicants never see Emergency Contact during normal flow or Review, and partial emergency info can be silently discarded.
- **Fix (5 Dec 2026):** after the last required step a draft goes to Emergency contact before Review, unless a contact is already saved or it was saved or skipped on this visit; Review lists every step the case uses (emergency included), so its emergency line now renders; the step is skipped only when all three fields are blank, otherwise name, relationship and phone are sent as typed and the server reports the missing field; the button reads "Skip for now" only when all three are blank. Checked in headless Chrome with a stand-in draft whose required steps were done: it opened on Emergency contact, a phone alone switched the button to "Save and continue" and sent `{"name":"","relationship":"","phone":"01811111111"}`, then Review listed Emergency contact.

### `[x]` M1-08 — Language toggle on `VerificationPage` refetches & resets wizard step; approval polling never refreshes `SessionContext`
- **Where:** `frontend/src/pages/VerificationPage.tsx:200-225, 264`
- **Detail:**
  1. `useEffect` (line 216) depends on `t` from `useLanguage()`, which changes on every BN/EN toggle, triggering `load(true)` and jumping the user back to the first incomplete step (or Review).
  2. `load()` never calls `refresh()` from `useSession()` when `mine.verified_member` flips `true`.
- **Impact:** Toggling language interrupts editing; approved members stay unverified in `SessionContext` when navigating to `/tours` until a full reload or SSE reconnect.
- **Fix (5 Dec 2026):** the first-load effect no longer depends on `t` (the latest translate function is read through a ref), so switching BN/EN neither fetches again nor moves the step; `load()` calls the session's `refresh()` when the server reports `verified_member` but the session does not, so an approval seen by the 30-second polling unlocks the badge and Tours at once. Checked in headless Chrome with a stand-in: on Personal details a language switch kept the step and made no new `/verifications/mine` request; a load answering `verified_member: true` to an unverified session made extra session checks (4 against 2 in development, where effects run twice).

### `[x]` M1-09 — `SessionContext` auth races (`signIn`, `refresh` vs `signOut`, expired-session `signOut`)
- **Where:** `frontend/src/context/SessionContext.tsx:89-98, 110-140, 154-160, 178-188`
- **Detail:**
  1. `signIn()` sets `account` without setting `status` to `'ready'` (and a late-failing initial `getSession()` can overwrite `status` to `'unreachable'`).
  2. `refresh()` has no generation counter, so an in-flight `refresh()` resolving after `signOut()` restores `account`.
  3. During `signOut()`, `logoutRequest()` runs `GET /auth/csrf` while `account` is still set; an expired session or concurrent 401 dispatches `AUTH_REQUIRED_EVENT` (which also calls `setSessionExpired(true)` inside `setAccount` updater), flashing *"Your session has expired"* immediately after intentional sign-out.
- **Impact:** Signed-in users can stay blocked on `AccountNeedsConnection`/`LoadingState`, signed-out users can be silently logged back in, or intentional logout triggers an error banner.
- **Fix (5 Dec 2026):** `SessionContext` keeps a generation counter bumped by sign-in, sign-out and expiry; the first session check and `refresh()` ignore an answer from an older generation, so a late answer cannot sign someone back in after sign-out or mark a fresh sign-in unreachable. `signIn()` sets `status` to `'ready'`. During an intentional sign-out a 401 (`AUTH_REQUIRED`) only signs out, without the "session expired" banner; a real expiry still shows it. The expiry handler no longer sets state inside a `setAccount` updater (it reads the account through a ref). Checked in headless Chrome with a stand-in whose logout answers 401 `AUTH_REQUIRED`: the previous code showed "Your session has expired" after Sign out, the new code does not; a real expiry event while signed in still shows it.

### `[x]` M1-10 — `SignInPage` self-redirect / stuck `"Please wait…"` loop & lost return URL / `?next=`
- **Where:** `frontend/src/pages/SignInPage.tsx:24, 50-53, 72-84, 141-146`, `frontend/src/components/common/SignInLink.tsx:11`
- **Detail:** `SessionExpiredBanner` (inside `EntryLayout` on `/login`, `/register`, `/guest`, `/forgot-password`) uses `<SignInLink>`, setting `state={{ from: pathname + search }}`. Clicking it on `/login` sets `target = '/login'`. After sign-in, `navigate('/login', { replace: true })` keeps `SignInPage` mounted with `leaving = true` / `busy = true`. Additionally, line 78 hardcodes `to="/overview"` instead of `target`, lines 141/144 (`/forgot-password`, `/register`) drop `location.state`, and `?next=` query parameter is not read.
- **Impact:** Users become stuck on `"Please wait…"` after signing in or lose their post-login redirect target.
- **Fix (5 Dec 2026):** new `utils/returnTo.ts`: after sign-in go to `state.from`, else `?next=`, else `/overview`; only same-site paths are accepted (no other site, no `//host`, no backslash) and never a sign-in or account page, which ends the "Please wait…" loop. `SignInLink` on an account page (the session-expired banner on `/login`) hands on the original return path instead of the account page. The signed-in "Continue" uses the return path instead of `/overview`. Links between Sign in, Register and Forgot password carry the return path. 4 new tests (`utils/returnTo.test.ts`). Checked in headless Chrome with a stand-in: `/login?next=/destinations` landed on `/destinations`; `/login` with `state.from=/login` landed on `/overview` and was not stuck; when already signed in, "Continue" pointed to `/destinations`.

### `[x]` M1-11 — `ResetPasswordPage` leaves stale member session in `SessionContext`
- **Where:** `frontend/src/pages/ResetPasswordPage.tsx:35-38, 65-80`
- **Detail:** After `confirmPasswordReset()` revokes all server sessions and displays *"For safety every device was signed out. Sign in with your new password."*, `ResetPasswordPage` neither refreshes nor clears `SessionContext`.
- **Impact:** Clicking *"Sign in"* hits `SignInPage`'s `session.kind === 'member'` guard and shows *"You are signed in as…"* instead of the login form.
- **Fix (5 Dec 2026):** after `confirmPasswordReset()` succeeds the page calls the session's `refresh()`; the server has revoked every session, so the app drops to the guest view and "Sign in" shows the form. Checked in headless Chrome as a signed-in member with a stand-in reset: after "Password changed", Sign in opened `/login` with the password field, not "You are signed in as…".

### `[x]` M1-12 — `AdvisoriesPanel` bypasses offline packs via network-only `getDestination()`
- **Where:** `frontend/src/components/destination/AdvisoriesPanel.tsx:4, 71-80`
- **Detail:** Calls network-only `getDestination(id)` instead of `loadDestination(id)` (`offline/destinationSource.ts`).
- **Impact:** On `OverviewPage`, clicking a downloaded destination's advisories while offline fails with a network error even when the offline pack exists locally, or can read SW cache without `from_expired_pack` marking.
- **Fix (5 Dec 2026):** `AdvisoriesPanel` loads through `loadDestination(id)` (`offline/destinationSource.ts`), the loader the destination page uses: offline it reads the downloaded pack (expired advisories marked `from_expired_pack`), online with a pack it refuses the service worker's saved copy, and a network failure falls back to the pack. Types and tests pass; not checked in a browser (needs a downloaded pack on the device).

### `[x]` M1-13 — Mobile front page (`/`) hides Language & Theme toggles off-screen (violates L1)
- **Where:** `frontend/src/components/layout/EntryLayout.tsx:260-328, 347`
- **Detail:** On viewports `< 1024px`, `#entry-hero` renders on screen while `#entry-choice` (which contains `<PreferenceToggles />`) starts translated off-screen and `inert`.
- **Impact:** Mobile visitors landing on `/` only see Bangla UI and a Bangla-only pill toggle with no one-tap switch to English (`UI-Architecture.md` L1).
- **Fix (5 Dec 2026):** The hero's brand row also holds `<PreferenceToggles />` below `lg` (`lg:hidden`), so the first phone screen has the one-tap language and theme switches; wide screens keep them on the choice side as before. Checked in headless Chrome at 360 px: "English" switches the page to English; on a 1440 px screen the hero shows no extra switches.

### `[x]` M1-14 — `NotificationBell` dropdown & flash toast clip ~130–160px off the left edge on mobile (360–390px)
- **Where:** `frontend/src/components/layout/NotificationBell.tsx:102, 109`, `frontend/src/components/layout/Navbar.tsx:87-89`
- **Detail:** `<NotificationBell />` sits ~200px left of the viewport's right edge (left of `PreferenceToggles` + `UserMenu`), yet its `w-80` dropdown and `w-72` flash toast use `absolute right-0`.
- **Impact:** Roughly half of the notification header, unread dots, text, and links clip off-screen on mobile phones.
- **Fix (5 Dec 2026):** Below `sm` the dropdown and the flash toast are `fixed inset-x-3 top-[4.25rem]` (the header has no transform, so this is the screen), full width less 12 px a side under the 64 px header; from `sm` up they keep `absolute right-0 top-12` with `w-80` / `w-72`. Checked in headless Chrome: the dropdown spans 12–348 px at 360 px and 12–378 px at 390 px, and is unchanged at 1280 px. The toast uses the same classes; not opened in the test (needs a live notification).

### `[x]` M1-15 — Closed mobile `Sidebar` stays keyboard-focusable off-screen, lacks Escape/focus handling, and clips vertically
- **Where:** `frontend/src/components/layout/Sidebar.tsx:98-102`
- **Detail:** Uses `-translate-x-full` without `inert` / `aria-hidden` / `invisible` when closed on `< 1024px`, has no `Escape` key or focus management when opened, and `<aside className="fixed top-0 bottom-0 ...">` lacks `overflow-y-auto`.
- **Impact:** Keyboard users Tab through ~11 hidden links before reaching the page; expanding Reviews or viewing at short heights / 200% zoom clips sign-out and legal links off-screen.
- **Fix (5 Dec 2026):** Below `lg` the closed drawer is `inert` and `aria-hidden` (wide screens untouched, via the shared `hooks/useMedia.ts`, moved out of `EntryLayout`). Opening it moves focus to the first menu item; Escape closes it; on closing, however it closed, focus returns to the menu button. The `<aside>` is `overflow-y-auto overscroll-contain`. Checked in headless Chrome at 360×420: Tab goes menu button → bell → switches → user card with nothing from the drawer; open focuses "Overview"; Escape closes and focuses the menu button; the drawer scrolls (582 px of content in 420 px); at 1280 px it is not inert.

### `[x]` M1-16 — `OfflinePacksPage` `SaveDestinations` swallows loading/error states while empty state points "below"
- **Where:** `frontend/src/pages/OfflinePacksPage.tsx:202-222, 251-261`
- **Detail:** `SaveDestinations` ignores `loading`, `error`, and `reload` from `useDestinationCatalog()`, returning `null` whenever `data` is missing, while the empty state instructs *"Choose a destination below and press 'Save'"*.
- **Impact:** During slow loads or API failures, users see a prompt pointing below to nothing with no spinner, error message, or retry button.
- **Fix (5 Dec 2026):** `SaveDestinations` uses `loading`, `error` and `reload` from `useDestinationCatalog()`: a spinner while the list loads; `ErrorState` with Try again on an error; a "server could not be reached" card with Try again when the catalogue fell back to saved destinations (network failure); and "no destinations to save right now" when the list is empty and nothing is saved. Checked in headless Chrome with the request held, then failed, then retried: spinner, failure card, then the list with Save buttons.

### `[x]` M1-17 — Rapid destination switching silently overwrites a saved draft onto the wrong destination
- **Where:** `frontend/src/hooks/useReviewDraft.ts:163-177, 215-228`
- **Detail:** Switching `X → Y → Z` quickly causes the `Y` render to schedule `pending.current = { destinationId: 'Y', fields: <X>, identity: id-X }`. The cleanup cancels the timeout without clearing `timer.current`/`pending.current`, so the `Z` load effect flushes `pending.current` to IndexedDB, overwriting draft `id-X` with `destination_id = 'Y'`.
- **Impact:** Silent draft corruption/reassignment across destinations.
- **Fix (5 Dec 2026):** While a destination's draft is being looked up (`looking.current`), the autosave effect records no snapshot and clears the timer, so a render that pairs the new destination with the previous destination's text and identity is never saved or flushed by a second quick switch; the lookup decides what to write, and now also saves text typed during the lookup when the form already holds that destination's draft. Checked in headless Chrome: type for X, switch to Y then Z 60 ms or 200 ms later; the old code stored X's text under Y, the new code keeps it under X. Typing for X and for Y separately still gives two drafts, and switching back restores X's text.

### `[x]` M1-18 — `SavedDrafts` hides Export/warning for 1 draft, omits active draft from Export, and "Clear all" deletes active draft
- **Where:** `frontend/src/pages/ReviewsPage.tsx:78-104`, `frontend/src/components/reviews/SavedDrafts.tsx:76-94, 220-233`
- **Detail:** `ReviewsPage` filters `activeDraftId` out into `otherDrafts` before passing to `SavedDrafts`. With 1 draft open, `SavedDrafts` returns `null` (hiding Export and the `persistence === 'refused'` warning). With ≥2 drafts, Export omits the active draft, while "Clear all" asks `"Delete all N drafts?"` (counting `otherDrafts`) and calls `clearUnsentDrafts(viewer)` which wipes all `N + 1` including the active draft in the form.
- **Impact:** Accidental loss of active draft work and inaccessible backup export.
- **Fix (5 Dec 2026):** `SavedDrafts` now gets every unsent draft plus `activeDraftId`: it lists only the others (so the card still never appears above the form for the draft being written, owner 1 Dec 2026), while Export includes all of them and "Clear all" counts all of them and says the draft open in the form is cleared too. When the open draft is the only one, a small `DraftBackupBar` under the form offers Export and the "browser may delete saved data" warning (owner's choice, 5 Dec 2026). Export and the warning are shared pieces (`ExportDrafts`, `PersistenceWarning`). Checked in headless Chrome: one draft shows no card and the bar below the form; two drafts show the card above listing one; Clear all asks "Delete all 2 drafts?" and mentions the form.

### `[x]` M1-19 — Guest edit version-conflict "Reload" never clears conflict banner or closes non-editable form
- **Where:** `frontend/src/components/reviews/ReceiptStatusPanel.tsx:24, 215-223`, `frontend/src/components/reviews/ReviewEditForm.tsx:58-64`
- **Detail:** `ReceiptStatusPanel` passes module-level constant `original={BLANK}` to `ReviewEditForm`. After clicking Reload on `REVIEW_VERSION_CONFLICT`, `refreshStatus()` does not change `original` reference, so `ReviewEditForm`'s `useEffect([original])` never resets `conflict` or hides the Reload prompt. Line 215 also omits `canEdit(status.status)`, leaving the form open if the review became non-editable.
- **Impact:** Guests cannot recover from version conflicts inside the edit form.
- **Fix (5 Dec 2026):** `ReviewEditForm`'s Reload now awaits `onReload`, which may return whether it worked; on success the conflict notice clears and the typed changes stay (as the notice promises), ready to save against the new version. `ReceiptStatusPanel.refreshStatus` returns that result and, if the reloaded review is no longer editable, closes the form with "can no longer be edited"; the form also renders only while `canEdit(status.status)`. The member edit page keeps its behaviour (its new `original` resets the form). Checked in headless Chrome against a stand-in API: a conflict at version 3, Reload, Save sends version 4 and succeeds with the typed title; with the review published meanwhile, Reload closes the form with the notice.

### `[x]` M1-20 — `ReviewEditPage` leaks `newMedia`/notices across `:id` changes; `ReviewPhotos.addFiles` uses stale closure; Save drops un-uploaded media
- **Where:** `frontend/src/pages/ReviewEditPage.tsx:27-67, 213`, `frontend/src/components/reviews/ReviewPhotos.tsx:113-139`
- **Detail:**
  1. Navigating `/account/reviews/A/edit` → `/account/reviews/B/edit` keeps `newMedia`, `mediaNotice`, and `mediaValidationError` (and doesn't revoke preview URLs), risking uploading Review A's photos onto Review B. `load()` also lacks cancellation.
  2. `ReviewPhotos.addFiles` spreads `[...photos, ...added]` after `await pixelCount` / `await videoSeconds` instead of `latest.current`, overwriting concurrent removals/alt-text/checkbox edits made during async checks.
  3. `<ReviewPhotos>` stays mutable during `uploadingMedia`, and clicking form Save navigates away even if `newMedia.length > 0` is still un-uploaded.
- **Impact:** Wrong photos can attach to the wrong review or silently resurrect/get lost.
- **Fix (5 Dec 2026):** (1) `ReviewEditPage` renders its editor keyed by the review id, so another review's edit page starts with no photos, notices or previews from the last (`ReviewPhotos` revokes its previews on unmount); `load()` drops answers from an earlier, slower load. (2) `ReviewPhotos.addFiles` adds to `latest.current`, the list as it is after the async checks. (3) `ReviewPhotos` takes `disabled` (a disabled fieldset) while uploading, and Save, while photos are not uploaded, stays on the page with "Upload the photos and video below, or remove them, before saving" and moves focus to the photos heading; the message clears once none are pending. Checked in headless Chrome against a stand-in API: a picked photo blocks Save with the message and focus; moving to another review's edit page shows its title and no photos. Parts 2 and the upload lock were not exercised in the browser.

### `[x]` M1-21 — `ReviewFeedSection` leaks items/filters across destination changes and traps users offline
- **Where:** `frontend/src/components/reviews/ReviewFeedSection.tsx:42-100, 134`
- **Detail:** `loadMore()` lacks abort/destination guard (appending previous destination's reviews + cursor if switched mid-request). `filters` and `moreError` persist across destination switches. Offline (`snapshot` truthy), line 134 hides the filter `<form>` while line 100 still applies previously selected filters.
- **Impact:** Cross-destination review pollution and an inescapable *"No loaded review matches these filters"* state offline.
- **Fix (5 Dec 2026):** `loadMore()` runs under an `AbortController` that a destination change, a reload of the feed or unmounting cancels, and an aborted answer is dropped. A destination change clears the items, cursor, filters, "more" error and busy state. The offline pack copy (no filter form) ignores the filters, so it can no longer be stuck on "No loaded review matches these filters". Checked in headless Chrome against a stand-in API: 5-star filter and a slow "Show more" on X, then client-side to Y, shows only Y's two reviews with filters reset. Note: today `DestinationDetailPage` unmounts the feed while the next destination loads, so the old code passed this test too; the fix makes the component safe by itself. The offline filter change was checked in code only (needs a downloaded pack offline).

### `[x]` M1-22 — `NotificationsPage` races, unhandled `markAllRead`, Unread tab keeps read items, external links & Email prefs bugs
- **Where:** `frontend/src/pages/NotificationsPage.tsx:43-64, 96-108, 138-147, 194-203, 234-236`
- **Detail:**
  1. Switching tabs (`All`/`Unread`/`Archived`) or clicking Load more has no cancellation/version guard.
  2. `markAllRead` has no `.catch()`, no busy guard, and doesn't remove newly read items from the `Unread` tab (same for single-item Mark read).
  3. External staff links (`target.external`) lack `onClick` to mark read; reading here never updates header `NotificationBell`.
  4. Initial `getNotificationPreferences()` catches and ignores errors, leaving `prefs === null` and spinning `<LoadingState />` forever.
- **Impact:** Wrong-tab overwrites, unhandled rejections, broken Unread tab & stuck spinner.
- **Fix (5 Dec 2026):** (1) Each tab load is numbered; answers for an older load (another tab, or "Load more" started before the switch) are dropped, and "Load more" has a busy guard and drops duplicates. (2) "Mark all read" has a busy state and shows an error on failure; on the Unread tab it empties the list. A single Mark read on the Unread tab removes the item. (3) The staff-dashboard link marks the item read like the in-app link (both only when unread), and the page sends `abhijatri:notifications-changed` after any change, which makes `NotificationBell` reload. (4) The email settings show `ErrorState` with Try again when they fail to load. Checked in headless Chrome against a stand-in API: Unread then All quickly shows the All list; Mark read on Unread removes it and the bell goes 2 → 1; the staff link marks read and the bell goes to 0; a failing Mark all read shows an error with no uncaught rejection; failing settings show Try again.

### `[x]` M1-23 — Raw English backend enum identifiers & strings rendered in Bangla UI
- **Where:** `frontend/src/pages/AppealsPage.tsx:80`, `frontend/src/pages/ReviewDetailPage.tsx:165, 174`, `frontend/src/pages/ReviewEditPage.tsx:208`, `frontend/src/pages/MyReviewsPage.tsx:219`, `frontend/src/components/ui/dialog.tsx:76`
- **Detail:**
  - `AppealsPage`: raw `{decision.label}` (`"review rejected"`, `"enforcement taken_down"`).
  - `ReviewDetailPage` & `ReviewEditPage`: raw `{m.state}` (`"awaiting_upload"`, `"pending"`, `"approved"`) and `{rev.status}` (`"SUPERSEDED"`).
  - `MyReviewsPage`: hardcoded English `request_id: {error.requestId}`.
  - `DialogContent` (`dialog.tsx:76`): hardcoded English `<span className="sr-only">Close</span>`.
- **Impact:** Untranslated machine strings exposed directly in Bangla (and end-user) UI and screen readers.
- **Fix (5 Dec 2026):** `AppealsPage` turns the API's machine `label` (`review rejected`, `review hidden`, `verification rejected`, `enforcement taken_down` / `removed` / `open`, the full set in backend `admin/cases.py`) into a sentence in the page language, falling back to the kind of decision. `reviewLabels.ts` gained `mediaStateLabel` (`awaiting_upload`, `pending`, `approved`, `rejected`, `removed`) and `revisionStatusLabel` (`PENDING`, `PUBLISHED`, `REJECTED`, `TOMBSTONED`, `SUPERSEDED`), used on `ReviewDetailPage` and `ReviewEditPage`; unknown values say "State not known" instead of the code. `MyReviewsPage` shows "Reference: <id>" like `ErrorState`, and the dialog's screen-reader Close is translated. Checked in headless Chrome in Bangla against a stand-in API: the appeals, review detail and edit pages show only Bangla words for these, and none of the raw codes appear. (Revision numbers there still use Latin digits: M1-26.)

### `[x]` M1-24 — Broken `role="radiogroup"` keyboard navigation & `ReceiptStatusPanel` live-region spam
- **Where:** `frontend/src/components/reviews/CategoryRatings.tsx:74-99`, `frontend/src/components/reviews/ReceiptStatusPanel.tsx:183`
- **Detail:**
  1. `CategoryRatings` uses `<div role="radiogroup">` + 5 `role="radio"` buttons per category with no arrow-key `onKeyDown` handler and no roving `tabIndex` (35 Tab stops across 7 categories).
  2. `ReceiptStatusPanel` wraps the entire interactive status, `ReviewEditForm`, and appeal `<textarea>`/`#appeal-count` inside `<div role="status">`, causing screen readers to announce the entire block on every keystroke.
- **Impact:** Major keyboard and screen-reader usability barriers.
- **Fix (5 Dec 2026):** (1) `CategoryRatings`: each category's stars are one Tab stop (the chosen star, or the first when none is chosen); ArrowRight/Up and ArrowLeft/Down move the choice with wrap-around, Home and End pick 1 and 5, and focus follows the choice, as with native radio buttons. (2) `ReceiptStatusPanel`: the block is no longer `role="status"`; only the status line is, so the edit form and appeal box inside it are no longer read out again on every keystroke (the notice line keeps its own `role="status"`). Checked in headless Chrome on the write form: 7 Tab stops instead of 35; Right, Right ×2, Left, End, Home give 1, 3, 2, 5, 1 with focus following; Tab moves to the next category. The live-region change was checked in code only (no screen reader in the test).

---

## Section 2: Medium Severity (`M1-25` – `M1-47`)

### `[x]` M1-25 — WCAG AA contrast failures across dark and light modes
- **Where:** `VerificationPage.tsx:299`, `NotificationBell.tsx:95, 137`, `RatingSummary.tsx:49, 67, 82, 90`, `ReviewFeedSection.tsx:201`
- **Detail:**
  - `VerificationPage` active step pill: `bg-forest-primary text-white` in dark mode (`#fff` on `#6faf4f`) = **2.65:1**.
  - `NotificationBell` badge: `bg-error-alert text-white` in dark mode = **2.89:1**; light timestamp `text-on-surface-variant/70` = **3.32:1**.
  - `RatingSummary` 11px counts (`opacity-75` over `bg-muted`): **2.91–4.05:1**.
  - `ReviewFeedSection` unfilled stars: `dark:text-dark-surface-2` (`#262626`) on `.tonal-card` (`#191919`) = **1.16:1** (effectively invisible).
- **Fix (5 Dec 2026):** Verification step pill: `bg-primary text-primary-foreground` (5.21:1 light, 7.23:1 dark). Bell badge: `dark:bg-red-700` with white (6.42:1); bell timestamp: `text-on-surface-variant` without `/70` (6.69:1). `RatingSummary`: the `opacity-75` counts are full strength (5.76:1 light, 6.0:1 dark), and the Community Rating pill uses `text-forest-container` because `text-primary` on `bg-muted` was 4.49:1 in light (now 5.74:1, dark 6.84:1). `ReviewFeedSection` unfilled stars: `dark:text-on-dark-muted` (6.97:1 on the card), as in `CategoryRatings`. Ratios computed from the theme values in `global.css`; the build has the new classes. Light-mode unfilled stars (`text-surface-muted`, 1.48:1) were left as they are: the rating is also given as text.

### `[x]` M1-26 — Latin digits in Bangla mode & `.font-en` stripping `Hind Siliguri` from Bangla text/dates
- **Where:** `NotificationBell.tsx:90, 96`; `NotificationsPage.tsx:127`; `RemovalRequestForm.tsx:37`; `GuestReviewForm.tsx:213, 222, 227, 509-512, 644`; `ReviewEditForm.tsx:112, 114, 195-197`; `ReceiptPanel.tsx:122`; `ReceiptStatusPanel.tsx:229, 232-235`; `ReviewPhotos.tsx:159, 213, 246`; `ReviewMediaGallery.tsx:7-11, 32, 44, 86`; `ReviewEditPage.tsx:65, 131, 138, 230`; `ReviewDetailPage.tsx:125, 145, 155, 174`; `MyReviewsPage.tsx:110, 244, 251`; `StatusViews.tsx:118-120`
- **Detail:** Raw numbers interpolated in Bangla templates (`${unread}`, `${noteMin}`, `${index + 1}`, `m:ss`, `{rating}/5`) render Latin `0-9` instead of `formatNumber(..., language)`, and wrapping Bangla text/formatted dates in `.font-en` strips `Hind Siliguri` in favor of `'Inter', system-ui !important`.
- **Fix (5 Dec 2026):** Every raw number inside a Bangla string (limits, counts, versions, ratings, upload progress, photo numbers, unread counts) now goes through `formatNumber(…, 'bn')`; counters (`12 / 6,000`), the bell badge, `{rating}/5` chips and the video length use the page language (new `localDigits()` in `utils/format.ts` for `m:ss`, with a unit test). `.font-en` was removed from dates, moderator reasons, counters and month inputs, and on `ErrorState`'s reference it now wraps only the id, so Bangla text keeps Hind Siliguri. It stays on Latin-only codes (guest ID, task id, phone buttons, the English-only health page). Pre-formatted values (`n`, `total`, `keepDays`, dates) were already right. Checked in headless Chrome in Bangla: the review detail page has no Latin digits, and on the write form only "MP4 (H.264)" remains; the body counter reads "০ / ৬,০০০ (কমপক্ষে ১)".

### `[x]` M1-27 — Fallback bilingual content via `pick()` lacks fallback `lang` attribute (violates L5)
- **Where:** `frontend/src/utils/format.ts:9-11` and callers (`AdvisoryCard.tsx`, `DestinationBanner.tsx`, `PlacesCard.tsx`, `DestinationDetailPage.tsx`, `OverviewPage.tsx`, `OfflinePacksPage.tsx`, `PackNotices.tsx`)
- **Detail:** `pick()` returns only `string`, so callers cannot tag fallback text (e.g., English fallback shown in Bangla mode) with its own `lang` attribute for screen readers and CSS `:lang(...)` rules.
- **Fix (5 Dec 2026):** New `pickLang(language, bn, en)` in `utils/format.ts` returns the language of what `pick` shows only when it is the fallback (otherwise `undefined`, so no attribute), with unit tests. The elements showing picked text carry it as `lang`: advisory title and text (`AdvisoryCard`), destination name, region and summary (`DestinationBanner`, `OverviewPage` cards), place title, text and photo label (`PlacesCard`), seasonality, restrictions and contact names (`DestinationDetailPage`), and pack names and regions (`OfflinePacksPage`). Picked text built into a sentence or an attribute (map labels, `PackNotices`, dialog titles) cannot carry its own `lang` and is unchanged. Checked in headless Chrome in Bangla with a destination that has only English name and seasonality: both get `lang="en"`, and fields present in Bangla get none.

### `[x]` M1-28 — Missing `lang` attribute on user review title & body
- **Where:** `frontend/src/pages/ReviewDetailPage.tsx:121, 146`, `frontend/src/pages/MyReviewsPage.tsx:250`
- **Detail:** Unlike `ReviewFeedSection.tsx:219-220`, neither page tags review titles/bodies from `review.language`. In English UI (`<html lang="en">`), a Bangla review `<h1>` gets `letter-spacing: -0.015em`, distorting conjuncts/matras.
- **Fix (5 Dec 2026):** New `reviewTextLang()` in `reviewLabels.ts` maps a review language (`BN` → `bn`, `EN` → `en`, `MIXED`/unknown → none, inheriting the page). `ReviewDetailPage` puts it on the title `<h1>` and the body from `detail.language`; `MyReviewsPage`, whose list has no language field, tags each title from its script with `detectReviewLanguage`, as the public feed does. Checked in headless Chrome: an English review on the Bangla detail page has `lang="en"` on title and body. The My reviews list was not opened in the test (no stand-in for it).

### `[x]` M1-29 — Hardcoded review enum labels instead of server `/review-parameters`
- **Where:** `frontend/src/components/reviews/GuestReviewForm.tsx:78, 427-462`, `frontend/src/components/reviews/ReviewEditForm.tsx:41, 210-222`, `frontend/src/pages/ReviewDetailPage.tsx:10, 148-155`
- **Detail:** Forms fetch `getReviewParameters()` (and cache it) yet ignore its `traveller_types`, `comfort_tiers`, and `languages`, rendering hardcoded maps from `reviewLabels.ts`. `ReviewDetailPage` ignores `/review-parameters` completely.
- **Fix (5 Dec 2026):** New `serverOptions(server, local)` in `reviewLabels.ts` turns the server's `traveller_types`, `comfort_tiers` and `languages` into the select choices and labels, falling back to the local lists while the parameters are not loaded (e.g. offline with nothing stored). `GuestReviewForm` and `ReviewEditForm` use it for all three selects; `ReviewDetailPage` now loads the (cached) parameters too and uses them for those three labels and the category names. Checked in headless Chrome in Bangla against a stand-in API with marked server labels: the write form's three selects and the detail page show the server's labels.

### `[x]` M1-30 — `Navbar` horizontal overflow at `420–455px` for signed-in members & empty `role="status"` live region
- **Where:** `frontend/src/components/layout/Navbar.tsx:50-89`
- **Detail:** At `min-[420px]`, `অভিযাত্রী` appears alongside the `shrink-0` right bar (`status` + `NotificationBell` + `PreferenceToggles` + `UserMenu` ≈ 423px total inside 388px inner width). Also `role="status"` uses `aria-label` while marking inner text `aria-hidden="true"`, preventing reliable live-region announcements.
- **Fix (5 Dec 2026):** The brand name beside the logo shows from 448 px (was 420) and the server-state pill has `px-1.5` below `sm` (was `px-3`), so a member's bar fits. The pill's `role="status"` now contains the full state as screen-reader text instead of an `aria-label` (live regions announce their content); the dot and the short visible word are `aria-hidden`. Checked in headless Chrome for a signed-in member, Bangla and English, at 360–800 px: before, Bangla overflowed at 420–440 px and lost its right padding up to 455 px; now no width overflows and the 16 px padding holds everywhere; the status element's text is "Server online".

### `[ ]` M1-31 — `OverviewPage` hides Community Rating when a destination has no local photo
- **Where:** `frontend/src/pages/OverviewPage.tsx:134-160`
- **Detail:** The `score !== null` badge renders only inside the `image ? (...)` branch. Destinations without a static photo in `data/destinationImages.ts` silently drop their Community Rating badge.

### `[ ]` M1-32 — `DestinationDetailPage` renders no `<h1>` on 404 / error / offline-uncached loads, stalling `BootCurtain`
- **Where:** `frontend/src/pages/DestinationDetailPage.tsx:96-129`, `frontend/src/components/common/BootCurtain.tsx:28-32`
- **Detail:** When `banner` is `null` (invalid ID, 404, or offline-uncached destination), `EmptyState`/`ErrorState` render without an `<h1>`, breaking landmark hierarchy and keeping `BootCurtain` up until the 2.5s `MAX_WAIT_MS` timeout.

### `[ ]` M1-33 — `DestinationMap` shows English Leaflet zoom controls in Bangla mode & never resets `failed`
- **Where:** `frontend/src/components/destination/DestinationMap.tsx:35-55, 81, 91`
- **Detail:** `zoomControl: true` uses Leaflet's English `"Zoom in"` / `"Zoom out"` titles/labels, and `failed` state is never cleared (`setFailed(false)`) when `useEffect` re-runs after an error.

### `[ ]` M1-34 — `OfflinePacksPage` `PackRow` lacks Cancel during update; `PackDownloadButton` keeps stale `size`
- **Where:** `frontend/src/pages/OfflinePacksPage.tsx:70, 102-111`, `frontend/src/components/offline/PackDownloadButton.tsx:25-35`
- **Detail:** Updating an existing pack disables `Update`/`Delete` with no `Cancel` button (unlike `SaveRow`). `PackDownloadButton` never resets `size` to `null` when `destinationId` changes.

### `[ ]` M1-35 — `NotificationBell` unhandled `markAllRead`, stale state on sign-out, missing Escape, invalid `aria-label` on `<span>`
- **Where:** `frontend/src/components/layout/NotificationBell.tsx:21-70, 113-133`
- **Detail:** Clicking "Mark all read" offline throws an unhandled rejection; signing out never clears `items`/`unread`/`open`/`offline`/`flash`; panel lacks `Escape` dismissal; unread dot puts `aria-label` on an unroled `<span>` instead of `sr-only`.

### `[ ]` M1-36 — `VerificationPage` loading flash, English-only districts/institution review, and `CameraCapture` stream leak / sticky error
- **Where:** `frontend/src/pages/VerificationPage.tsx:73-93, 245-290, 338, 449, 452`
- **Detail:**
  1. Before `getMyVerification()` resolves (`data === null`), line 284 flashes red *"Verify your email first."* with a disabled Start button.
  2. All 64 districts and `student.institution_name` on Review render English-only in Bangla mode.
  3. `CameraCapture` leaks a `MediaStream` if unmounted or double-clicked while `getUserMedia()` is pending, and never clears prior `error` on retry.

### `[ ]` M1-37 — `MyReportsPage` double-click duplicates rows, load-more error wipes list, missing loading state on retry
- **Where:** `frontend/src/pages/MyReportsPage.tsx:26-42, 58-59, 83-87`
- **Detail:** "Show more" has no `loadingMore` disabled state (double-click duplicates `cursor` page), failed load-more replaces the entire list with `<ErrorState />`, and retry/account switch never sets `loading` or clears prior items.

### `[ ]` M1-38 — `MyReviewsPage` & `ReviewDetailPage` `loadMore` race, invalid Appeal links, refetch on BN/EN toggle, stale `:id` state
- **Where:** `frontend/src/pages/MyReviewsPage.tsx:78-117, 266`, `frontend/src/pages/ReviewDetailPage.tsx:35-61, 139`
- **Detail:** `MyReviewsPage.loadMore` lacks cancellation across filter/auth changes and never resets `moreError`. Both pages show Appeal links unconditionally without `canAppealRejection(...)`. `ReviewDetailPage` depends on `language` (refetching + flashing `<LoadingState />` on toggle), lacks cancellation, and keeps `confirming`/`message`/`destinationName` across `:id` changes.

### `[ ]` M1-39 — Second draft for same destination (offline pending + existing member draft) permanently unopenable
- **Where:** `frontend/src/components/reviews/SavedDrafts.tsx:153`, `frontend/src/components/reviews/GuestReviewForm.tsx:158-162`, `frontend/src/hooks/useReviewDraft.ts:163-166`
- **Detail:** `SavedDrafts.onOpen` passes `destination_id` instead of `client_draft_id`, and `useReviewDraft` loads only `findDraft(destinationId, viewer)` (newest only), leaving older drafts for the same destination unopenable.

### `[ ]` M1-40 — Guest withdrawal does not refresh version on `REVIEW_VERSION_CONFLICT`
- **Where:** `frontend/src/components/reviews/ReceiptStatusPanel.tsx:80-95`
- **Detail:** Unlike `ReviewDetailPage` and `MyReviewsPage`, `ReceiptStatusPanel.withdraw` catches conflicts without re-fetching `getReceiptStatus`, leaving `status.version` permanently stale.

### `[ ]` M1-41 — Turnstile & form reset bugs (`TurnstileWidget`, `GuestReviewForm`, `ReportReview`, `RemovalRequestForm`)
- **Where:** `TurnstileWidget.tsx:43-67`, `GuestReviewForm.tsx:85-87, 164-171, 327-332, 552`, `ReportReview.tsx:159`, `RemovalRequestForm.tsx:102-105, 144`
- **Detail:** `TurnstileWidget` doesn't reset `failed` when `action`/`language` changes, ignores `cancelled` in `.catch`, and doesn't clear token on unmount. `GuestReviewForm` bumps `turnstileKey` without clearing `turnstileToken` (kept if browser goes offline and widget unmounts), `clearForm()` leaks `previewUrl`s and keeps `fieldErrors`/`formError`, and `initialDestinationId` (`?destination=...`) updates are ignored while mounted. Cancel buttons in `ReportReview` and `RemovalRequestForm` keep stale error state.

### `[ ]` M1-42 — `accountErrorMessage` & verification field maps hide specific localized server errors
- **Where:** `AccountUi.tsx:45-73`, `AppealsPage.tsx:33, 49`, `NotificationsPage.tsx:90, 106, 119`, `RegisterPage.tsx:51-61`, `VerificationPage.tsx:127-155`
- **Detail:** Fallback `default:` discards specific backend messages (`DUPLICATE_APPEAL`, `APPEAL_WINDOW_CLOSED`, invalid `digest_timezone` 422s). `RegisterPage` sets inline `VALIDATION_FAILED` field errors and still falls through to a red top banner. `VerificationPage` `FIELD_NAMES`/`FIELD_PROBLEMS` omit `emergency_name`, `emergency_relationship`, `current_area`, `institution_id`, `TOO_LONG`, and image codes (`TYPE`, `BROKEN`, `TOO_MANY_PIXELS`).

### `[ ]` M1-43 — `AppealsPage` code-point counter vs UTF-16 button disable mismatch, BN/EN refetch, missing loading/retry
- **Where:** `frontend/src/pages/AppealsPage.tsx:29-39, 96, 107`
- **Detail:** Live counter uses `[...text].length` (code points) while button `disabled` checks UTF-16 `.length < 10`. Also `load` depends on `[t]` (unnecessary refetch on toggle) and shows neither `<LoadingState />` while `data === null` nor a retry button on load failure.

### `[ ]` M1-44 — `SignInPage`/`RegisterPage` resend-verification lacks busy guard & keeps stale errors; `VerifyEmailPage` `started` ref & language bugs
- **Where:** `SignInPage.tsx:62-70, 95-105`, `RegisterPage.tsx:69-78, 109-114`, `VerifyEmailPage.tsx:19-29`, `api/auth.ts:83, 109-110`
- **Detail:** Resend buttons allow double-submit and leave previous red `formError` visible alongside green resend confirmation (`SignInPage.resend` also sends unvalidated `email`). `VerifyEmailPage` uses a boolean `started` ref (ignoring new `token_hash` values), freezes error messages in mount-time language, and lacks timeout / `<SlowNetworkHint />` on POST verification/reset requests.

### `[ ]` M1-45 — `GuestEntryPage` `autoFocus` stolen by `EntryLayout` 450ms focus timer; `#guest-name-error` omits `role="alert"`
- **Where:** `frontend/src/pages/GuestEntryPage.tsx:141, 147-151`, `frontend/src/components/layout/EntryLayout.tsx:199-203`
- **Detail:** `EntryLayout`'s 450ms timer shifts focus to `formPanel` right after `#guest-name` takes `autoFocus`, interrupting typing; `#guest-name-error` has no `role="alert"`.

### `[ ]` M1-46 — Touch targets `< 44px` across primary destination CTAs, dialogs, reviews & account controls
- **Where:** `DestinationBanner.tsx:109` (`min-h-9`), `OverviewPage.tsx:163` (`min-h-9`), `dialog.tsx:73` (16×16px close `×`), `StatusBanners.tsx:73, 80` (`min-h-[40px]`), `Sidebar.tsx:245-253` (~16px legal links), `NotificationBell.tsx:115` (~16px button), `ReportReview.tsx:99-159` (36–40px), `ReviewPhotos.tsx:219-247` (16–40px), `SavedDrafts.tsx:150-223` (`size="sm"` 40px), `GuestReviewForm.tsx:608` (40px), `NotificationsPage.tsx:139-218` (~16px), `AppealsPage.tsx:129` (~16px), `VerificationPage.tsx:468` (no `min-h-11`), `SignInPage.tsx:99, 141-146`, `ForgotPasswordPage.tsx:82`, `RegisterPage.tsx:112`
- **Detail:** Interactive buttons, checkboxes, and links measure 16–40px vertically/horizontally, below the 44×44px target standard (`Design.md` §5.1).

### `[ ]` M1-47 — Form/ARIA accessibility gaps across review & account screens
- **Where:** `ReviewEditForm.tsx:66-71`; `GuestReviewForm.tsx:195-205, 553`; `ReceiptStatusPanel.tsx:148-163`; `ReportReview.tsx:137-147`; `ReviewPhotos.tsx:215-237`; `VerificationPage.tsx:57-64`; `AccountUi.tsx:84, 91`; `NotificationsPage.tsx:152-166, 186, 238-257`; `MyReviewsPage.tsx:251`; `ReviewDetailPage.tsx:145`
- **Detail:**
  - `ReviewEditForm` calls `.focus()` on non-focusable `<div role="radiogroup">`; `GuestReviewForm` calls `.focus()` on non-focusable Turnstile wrapper `<div>` before falling back.
  - Missing `aria-invalid`/`aria-describedby`/`aria-required` on `ReceiptStatusPanel` lookup inputs, `ReportReview` contact input, `ReviewPhotos` alt/ownership fields, and `VerificationPage` `LabeledField`.
  - `AccountUi` `Field` references `${id}-hint` in `aria-describedby` even when `error` suppresses rendering the hint element.
  - `NotificationsPage` `role="tablist"` lacks `aria-label` (tabs lack `type="button"`/`aria-controls`/`role="tabpanel"`), `<fieldset>` lacks `<legend>`, unread dot uses `aria-label` on generic `<span>`.
  - `MyReviewsPage:251` puts `aria-label` on `<p>` (masking timestamp); `ReviewDetailPage:145` lacks `role="img"` / `aria-hidden="true"` on stars.

---

## Section 3: Low Severity (`M1-48` – `M1-55`)

### `[ ]` M1-48 — `EntryLayout` `#entry-hero` clips on short viewports / 200% zoom without vertical scrolling
- **Where:** `frontend/src/components/layout/EntryLayout.tsx:249, 264, 289`
- **Detail:** `#entry-hero` uses `overflow-hidden` inside `h-dvh` (unlike `#entry-choice` and `#entry-form` which use `overflow-y-auto`), clipping content on short landscape screens or 200% zoom.

### `[ ]` M1-49 — `DestinationBanner` unused `pb-16` on mobile detail page & reversed Bangla `sr-only` word order
- **Where:** `frontend/src/components/destination/DestinationBanner.tsx:74, 111-112`, `frontend/src/pages/OverviewPage.tsx:164-165`
- **Detail:** `pb-16` reserves 64px even when `listed` is undefined on `DestinationDetailPage`; concatenating `<span className="sr-only"> {name}</span>` after the verb produces `"দেখুন কক্সবাজার"` instead of Bangla SOV order (L9).

### `[ ]` M1-50 — `Sidebar` primary `<nav>` lacks `aria-label` when multiple `<nav>` landmarks exist
- **Where:** `frontend/src/components/layout/Sidebar.tsx:120, 244`
- **Detail:** Secondary legal `<nav>` has `aria-label`, but primary `<nav>` does not.

### `[ ]` M1-51 — `RatingSummary` Bangla term deviates from fixed product term in `UI-Architecture.md` §1.1
- **Where:** `frontend/src/components/destination/RatingSummary.tsx:65`
- **Detail:** Uses `'সম্পাদকীয় গন্তব্য নির্বাচন'` instead of `'সম্পাদকীয় সীডেড নির্বাচন'`.

### `[ ]` M1-52 — `RegisterPage` English confirmation omits anti-enumeration qualifier present in Bangla
- **Where:** `frontend/src/pages/RegisterPage.tsx:104-107`
- **Detail:** Bangla includes `"(যদি এটি নতুন হয়)"` ("if it is new"), whereas English unconditionally states *"We sent a verification link to …"*.

### `[ ]` M1-53 — `ThemeContext` rapid view-transition toggle race & unhandled `transition.finished` rejection
- **Where:** `frontend/src/context/ThemeContext.tsx:51-56`
- **Detail:** Toggling twice within 650ms lets the first skipped transition's `.finally()` strip `theme-reveal` mid-animation and can trigger an unhandled promise rejection.

### `[ ]` M1-54 — `ResetPasswordPage` ignores GoTrue `WEAK` password error; `VerifyEmailPage` `XCircle` misses dark-mode color
- **Where:** `frontend/src/pages/ResetPasswordPage.tsx:38-60`, `frontend/src/pages/VerifyEmailPage.tsx:52`
- **Detail:** `ResetPasswordPage` leaves a spent recovery form open after `code: 'WEAK'` instead of showing `linkDead`; `VerifyEmailPage` `<XCircle>` uses `text-red-600` without `dark:text-red-400`.

### `[ ]` M1-55 — Review media polish: `ReviewEditPage` progress off-by-one, `ReviewPhotos` mixed video/photo numbering, `ReviewMediaGallery` expired URL handling
- **Where:** `frontend/src/pages/ReviewEditPage.tsx:89-90, 230`, `frontend/src/components/reviews/ReviewPhotos.tsx:203, 213, 246`, `frontend/src/components/reviews/ReviewMediaGallery.tsx:57-82`
- **Detail:** Edit media upload displays `0/1` instead of `1/1`; attaching a video before a photo labels the first photo `"photo 2"`; `ReviewMediaGallery` lacks `onError` recovery hint when ~1h signed URLs expire.

---

## Section 4: Verified Clean Areas

- **`localStorage` safety:** `safeStorage.ts`, `api/guests.ts`, `api/reviews.ts`, `offline/guestScope.ts`, and `public/boot.js` wrap `localStorage` access in `try/catch` (privacy-mode safe).
- **Initial `Accept-Language` sync:** `public/boot.js` sets `<html lang>` synchronously before modules run, and `LanguageProvider` sets it inside its `useState` initializer prior to child effects.
- **Leaflet & React inline style CSP compatibility:** External Leaflet CSS loads under `style-src-elem 'self'` and inline style attributes load under `style-src-attr 'unsafe-inline'`.
- **Auth validation & verification label maps:** `utils/authValidation.ts` and `utils/verificationLabels.ts` match backend rules and have unit test coverage.
