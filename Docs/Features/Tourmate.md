# TourMate: Product Specification

**Status:** Draft for owner review, 21 December 2026. Nothing in this document is approved until the owner signs off
the open decisions in section 15.

**Companions:** [`Docs/Frontend/Tourmate-Frontend.md`](../Frontend/Tourmate-Frontend.md) (frontend blueprint and
readiness) and [`Docs/Backend/Tourmate-Backend.md`](../Backend/Tourmate-Backend.md) (backend blueprint and readiness).

**Builds on (normative for the rules they define):** `Features/Verified Users Interface.md` (VUI, the tour rules),
`Features/Verified Users Interface Architechture.md` (VUA), `Features/Verified user sign-up form.md` (VSF),
`Features/Cost-Splitter-System-Design.md` (CSD), `Features/Cost-Planner.md`, `Features/Community.md`,
`Features/Moderation-Dashboard-Specification.md`, `Features/Notification-Documentation.md`, `Docs/api/API.md`.
This document does not repeat their rules. It defines what TourMate is as a product, its boundaries with the rest of
Abhijatri, what is built today (verified in code), and what is still needed.

**Location note.** Earlier feature specifications live in the root `Features/` folder. The owner asked for this one at
`Docs/Features/Tourmate.md`. Both locations are valid until the owner decides where feature specs live (TM-D11).

---

## 0. How to Read the Status Labels

Every feature row carries one status. A status was assigned only after reading the code on `main` (21 December 2026).

| Label             | Meaning                                                                                                   |
| ----------------- | --------------------------------------------------------------------------------------------------------- |
| **Implemented**   | Backend and a usable user interface exist in the repository and behave as described.                     |
| **API only**      | The backend routes and tables exist; the user interface is missing or does not expose the behaviour.      |
| **Partial**       | Some of the described behaviour exists; the gap is stated in the row.                                     |
| **Specified**     | Described in an existing spec (VUI, CSD, ...) but not built.                                              |
| **Proposed**      | New in this document. Not built, not specified elsewhere. Needs owner approval where section 15 says so. |
| **Out of scope**  | Deliberately not part of TourMate (section 1.4).                                                          |

---

## 1. Vision, Objectives and Boundaries

### 1.1 Vision

**TourMate is the trip layer of Abhijatri.** It turns information into a trip that actually happens: one shared place
where a person or a group plans the trip, agrees on it, finds trustworthy companions when needed, coordinates before and
during the journey, settles costs, and feeds what they learned back to the next traveller.

Promise to the user: _"Plan with less guesswork, travel with people you can trust, and settle up without awkwardness."_

### 1.2 Product boundary (owner decision, 21 December 2026)

The owner chose **"TourMate is the trip layer"** over "TourMate is the whole product". Consequences:

1. **Abhijatri is the ecosystem.** Destinations, ratings and reviews, offline packs, the Cost Planner, the Cost
   Splitter (ledgers), the Community and the staff dashboard remain separate modules with their own owners and specs.
2. **TourMate owns the Trip.** The Trip is the object that ties those modules together for one journey: who is going,
   when, where, the plan, the budget, the people, the conversation, safety, and what happens after.
3. **TourMate consumes other modules through narrow contracts**, never by reading or writing their tables directly. The
   existing `app/ledgers/tour_link.py` adapter is the reference pattern (section 13).

```mermaid
flowchart LR
  subgraph Abhijatri["Abhijatri platform"]
    D["Destinations, advisories, contacts<br/>(Implemented)"]
    R["Reviews and ratings<br/>(Implemented)"]
    O["Offline packs<br/>(Implemented)"]
    P["Cost Planner and Trip Briefs<br/>(API and screens implemented)"]
    L["Cost Splitter ledgers<br/>(Implemented)"]
    C["Community<br/>(backend implemented, minimal UI)"]
    V["Verification<br/>(Implemented)"]
    M["Moderation and staff dashboard<br/>(Implemented)"]
    N["Notifications outbox, SSE, email<br/>(Implemented)"]
    T(["TourMate: the Trip layer"])
  end
  T -- "reads destination, advisories, contacts" --> D
  T -- "post-trip review prompt (Proposed)" --> R
  T -- "estimate snapshot (Proposed)" --> P
  T -- "tour ledger via tour_link (Implemented)" --> L
  T -- "post-trip field report (Proposed)" --> C
  T -- "verification_attributes (Implemented)" --> V
  T -- "tasks, cases, sanctions (Implemented)" --> M
  T -- "outbox topics tour.* (Implemented)" --> N
```

### 1.3 Objectives (measurable)

| #   | Objective                                                                 | Measure (target for the first public release)                                                                  |
| --- | ------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| O1  | Make group trips happen instead of dying in chat threads                  | At least 50% of published open tours reach Confirmed before their recruitment deadline                         |
| O2  | Make strangers safe to travel with                                        | 100% of people in open tours are moderator-verified adults; zero confirmed tours without a reachable organiser |
| O3  | Remove money awkwardness                                                  | At least 80% of confirmed tours with expenses end with every balance settled or confirmed                     |
| O4  | Connect planning to the trip                                              | At least 30% of trips carry an itinerary or a planner estimate (after Phase R2)                               |
| O5  | Work where the network does not                                           | Chat, itinerary and safety information readable offline on a 360 px phone; queued writes never duplicate       |
| O6  | Feed knowledge back                                                       | At least 20% of completed trips produce a review or a dated field report (after Phase R3)                     |

### 1.4 What TourMate is not

| Not this                          | Why                                                                                                       | Where it goes instead                              |
| --------------------------------- | --------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| A booking or payment platform     | Abhijatri never moves, holds or requests money (SRS C3, C8; CSD). Tickets and rooms are booked elsewhere. | Links out to providers (Proposed, TM-D9); Vendors and sandbox Payments stay Execution steps 13 and 14 |
| A destination directory           | Destinations already exist as their own module.                                                           | Destinations module                               |
| A social network or dating space  | No followers, likes, public profiles or cold direct messages (VUI 10.2).                                   | Community (moderated discussion, no DMs)          |
| A general chatbot                 | AI must work inside real planning steps and only on platform data (section 9.12).                         | Proposed AI planning assistant (Phase R4)         |
| Live location tracking            | Privacy and battery cost; not needed for the safety model (VUI 13.4.5).                                   | Deferred                                          |

---

## 2. Platform Context (verified on `main`, 21 December 2026)

| Abhijatri module        | Code                                                                 | State                                                                                                        | What TourMate uses from it                                       |
| ----------------------- | -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------- |
| Accounts and sessions   | `backend/app/auth/`, `frontend/src/context/SessionContext.tsx`       | Implemented. Supabase Auth proxied by the API; HttpOnly cookies; CSRF on writes                               | Member session, CSRF                                             |
| Verification            | `backend/app/verification/`, `frontend/src/pages/VerificationPage.tsx` | Implemented. Seven-step application; phone OTP auto-verifies while there is no SMS gateway               | `verification_attributes` (gender, birth year, student, district) |
| Destinations            | `backend/app/destination_api.py`, `destination_services.py`          | Implemented. Five seeded destinations; guide items have no coordinates                                       | Destinations, advisories, emergency contacts                     |
| Reviews and ratings     | `backend/app/services.py`, `review_lists.py`, `rating_integrity.py`  | Implemented                                                                                                  | Post-trip review prompt (Proposed)                               |
| Offline packs           | `backend/app/offline/`, `frontend/src/offline/`                      | Implemented (IndexedDB version 4)                                                                            | Destination data offline during a trip                            |
| Cost Planner            | `backend/app/planner/`, `frontend/src/pages/PlannerPage.tsx`         | Implemented. Deterministic estimates, Trip Briefs, suggestions, Google live places (key not configured)      | Estimate snapshot for a trip (Proposed)                          |
| Cost Splitter           | `backend/app/ledgers/`, `frontend/src/features/ledgers/`             | Implemented. Standalone and tour-linked ledgers                                                               | The tour's Budget tab (Implemented through `tour_link.py`)        |
| Community               | `backend/app/community/`, `frontend/src/features/community/`         | Backend implemented (migration 0028); minimal test UI                                                         | Post-trip field report (Proposed); shared `user_blocks`           |
| Moderation and staff    | `backend/app/admin/`, `staff/`                                       | Implemented                                                                                                  | Queue tasks, enforcement cases, sanctions, appeals, audit        |
| Notifications           | `backend/app/notify/`                                                | Implemented. Outbox, in-app, email, server-sent events. No Web Push                                         | `tour.*` topics                                                  |
| **TourMate (Tours)**    | `backend/app/tours/` (15 files, about 4,800 lines), `frontend/src/pages/ToursPage.tsx` (257 lines), `staff/src/screens/Tours.tsx` | **Backend P0/P1 implemented** (migration 0024, 69 HTTP routes plus one WebSocket). **Frontend minimal.** | This document                                                     |

The detailed code audit is in the companion documents: frontend section 2, backend sections 2 and 3.

---

## 3. Users

### 3.1 User groups

| Group                                  | Priority  | What they need from TourMate                                                                          | Account level needed (today)                                   |
| -------------------------------------- | --------- | ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| Independent travellers (solo, couples) | Primary   | Find a group to share costs and safety; plan a short trip; know the real cost                         | Verified Member to join open tours                              |
| Group travellers (friends, students, families, colleagues) | Primary | One place to plan, agree dates, share the itinerary, split costs, stay safe                 | Verified Member for every person today; Proposed: Member for private trips (TM-D1) |
| Domestic tourists                      | Primary   | Trustworthy, dated, local information inside the trip (advisories, contacts, prices)                 | Member                                                          |
| Local service providers                | Secondary | Be found and contacted by travellers                                                                  | Not served by TourMate yet; Vendors is Execution step 13 (TM-D9) |
| Contributors and experienced travellers | Secondary | Share what they learned after a trip                                                                 | Verified Member (Community writes); any member for reviews     |

### 3.2 Account levels (Implemented, VUI 2.1)

| Level                      | TourMate access today                                                                           |
| -------------------------- | ----------------------------------------------------------------------------------------------- |
| Guest                      | No tour data. Proposed: a public explainer page (section 9.1)                                    |
| Member (email verified)    | `GET /tours/access` answers `NOT_VERIFIED`; landing page with "Start verification"              |
| Verified Member, 18 or over | Full access to every tour route                                                                |
| Restricted Verified Member | Reads existing tours; writes refused with `403 ACCOUNT_RESTRICTED`                               |
| Staff (moderator, superadmin) | Tour Operations in the staff app; no routine access to private content (break-glass only)    |

### 3.3 Roles inside a trip (Implemented, `backend/app/tours/policy.py` `PERMISSIONS`)

| Action                                   | Creator | Co-organizer | Tourmate      |
| ---------------------------------------- | ------- | ------------ | ------------- |
| Edit basics, rules, itinerary            | Yes     | Yes          | Suggest only  |
| Change dates, destinations, size, policy | Yes     | No           | No            |
| Approve or decline requests; invite      | Yes     | Yes          | No            |
| Remove a tourmate                        | Yes     | Yes (not another organiser) | No |
| Appoint co-organizers; transfer ownership; cancel | Yes | No       | No            |
| Pause, close, reopen recruitment; regenerate code | Yes | Yes      | No            |
| Pin, delete any chat message             | Yes     | Yes          | Own only      |
| Post and read chat                       | Yes     | Yes          | Yes           |
| Add expenses (ledger)                    | Yes     | Yes          | Yes           |
| Meeting points, check-ins, see others' emergency details (Ongoing or SOS) | Yes | Yes | No   |
| Own safety details                       | Yes     | Yes          | Yes           |

Staff actions go through Tour Operations (section 9.14), not this table.

---

## 4. Feature Inventory

| ID     | Feature                                        | Purpose                                                                 | Owner module          | Status (21 Dec 2026)                                                                      | Priority |
| ------ | ---------------------------------------------- | ----------------------------------------------------------------------- | --------------------- | ----------------------------------------------------------------------------------------- | -------- |
| TM-F01 | Access gate and landing                        | Only verified adults reach tour data; others learn how to qualify      | TourMate              | Implemented (basic landing)                                                               | P0       |
| TM-F02 | Verified dashboard                             | One home for tours, requests, invitations, alerts                       | TourMate              | Partial: API complete; UI shows alerts, my tours, drafts, requests, invitations, suggested | P0       |
| TM-F03 | Travel preference profile                      | Inputs for matching                                                     | TourMate              | Partial: API complete; UI edits budget, style, pace, languages and discovery only; no date ranges, destinations or activities                      | P0       |
| TM-F04 | Create and publish a tour (wizard)             | Publish a recruiting tour with rules, deadline, size, budget            | TourMate              | API only: UI is one form with no deadline, budget, rules, join question or publish step on the form | P0 |
| TM-F05 | Access policies                                | Control who may request                                                 | TourMate              | Implemented (server); UI select exists                                                    | P0       |
| TM-F06 | Lifecycle, automatic confirmation, At Risk, deadlines | Make a tour real at the minimum; cancel cleanly when it is not     | TourMate              | Implemented (server, scheduler)                                                           | P0       |
| TM-F07 | Join requests and approval                     | Fair, audited, human-approved joining                                   | TourMate              | Partial: approve and decline in UI with fixed reason `OTHER`; no join-question answer, companions or seats in UI | P0 |
| TM-F08 | Find Tours with compatibility score            | Discover suitable recruiting tours                                      | TourMate              | Partial: 4 filters and sort in UI; server ignores the `activity` filter and never receives budget, size, seats or starts-within filters (backend 3.2) | P0 |
| TM-F09 | Tour code, private link, public ID             | Share invite-only tours safely                                          | TourMate              | Implemented                                                                               | P0       |
| TM-F10 | Workspace: Overview and Tourmates              | The tour's home and member list                                         | TourMate              | Partial: report and cancel use `window.prompt`; role and removal actions partly exposed  | P0       |
| TM-F11 | Itinerary (day plan, suggestions)              | Shared day-by-day plan                                                  | TourMate              | API only: UI is read-only                                                                  | P1       |
| TM-F12 | Native tour chat with offline queue            | Safe group talk without exposing phone numbers                          | TourMate              | Partial: REST polling every 5 s; WebSocket gateway unused by the client; offline outbox works | P1   |
| TM-F13 | Budget (tour ledger)                           | Shared expenses, fair split, confirmed settlements                      | Cost Splitter         | Implemented (Budget tab renders `LedgerView`)                                             | P1       |
| TM-F14 | Safety (contacts, medical notes, meeting points, check-ins, SOS) | Safety before and during the trip                    | TourMate              | Partial: all except adding or deleting meeting points in UI                              | P1       |
| TM-F15 | Find People and direct invitations             | Invite compatible opted-in travellers                                   | TourMate              | Partial: API complete; UI needs a raw public ID and has no invite flow from a card        | P1 (see TM-D4) |
| TM-F16 | Co-organizers, ownership transfer, recruitment controls | Share the organiser load                                       | TourMate              | API only (role change partly in UI)                                                       | P1       |
| TM-F17 | Key-detail change notice (72 h window)         | Fairness when plans change                                              | TourMate              | API only (`change_window_until` returned, not shown)                                       | P1       |
| TM-F18 | Reports, blocks, Tour Operations, break-glass  | Trust and moderation                                                    | TourMate + Moderation | Implemented (staff app); member block UI missing                                         | P0/P1    |
| TM-F19 | Notifications for tour events                  | Nobody misses a decision                                                | Notifications         | Implemented (in-app, email, SSE); Web Push missing                                        | P0       |
| TM-F20 | **Trip modes: private trip and open tour**     | Let friends and families plan without stranger-tour rules              | TourMate              | **Proposed (TM-D1)**                                                                      | P1       |
| TM-F21 | Planner estimate inside a trip                 | Know the expected cost from the plan                                    | TourMate + Planner    | Proposed (TM-D2)                                                                          | P1       |
| TM-F22 | Date poll                                      | Agree dates before committing                                           | TourMate              | Proposed                                                                                   | P1       |
| TM-F23 | Bookings tracker                               | Know who booked which ticket or room, with no payments                  | TourMate              | Proposed                                                                                   | P2       |
| TM-F24 | Trip checklist                                 | Documents and items per trip (for example ID copies)                    | TourMate              | Proposed                                                                                   | P2       |
| TM-F25 | Places and itinerary builder                   | Itinerary stops linked to real places with coordinates                 | Destinations + TourMate | Proposed (TM-D5); blocked on the places decision (Backend-Implemented 14.3 "P1")        | P2       |
| TM-F26 | Post-trip loop                                 | Reviews, field reports and tourmate feedback after a trip               | TourMate + Reviews + Community | Specified (VUI S15, P2); integration Proposed                                   | P2       |
| TM-F27 | Web Push notifications                         | Alerts when the app is closed (SOS, confirmation)                       | Notifications         | Proposed                                                                                   | P2       |
| TM-F28 | Chat media and polls                           | Photos, short videos, quick decisions                                   | TourMate              | Specified (VUI 14.3, P2)                                                                   | P3       |
| TM-F29 | AI planning assistant                          | Draft itineraries and answer planning questions from platform data      | TourMate + Planner    | Proposed (TM-D6)                                                                           | P3       |
| TM-F30 | Hosted tours by verified organisers or agencies | Real-world organiser-led group tours                                   | Vendors (step 13)     | Proposed (TM-D9)                                                                           | Later    |
| TM-F31 | Outbound booking links                         | Book transport and stays with existing providers                        | TourMate              | Proposed (TM-D9; provider list unverified)                                                 | P2       |
| TM-F32 | Calendar export (.ics)                         | Put the trip in the phone calendar                                      | TourMate              | Specified (VUI P2)                                                                         | P2       |

---

## 5. The Trip Model

### 5.1 Today (Implemented)

A trip is a row in `tours`. Every tour is an **open tour** in today's model: it has an access policy, a recruitment
deadline, a minimum and a maximum, and it recruits Verified Members through Find Tours, a code, a link or an invitation.
"Invite only" hides it from Find Tours but keeps the same rules.

### 5.2 Proposed: two modes (owner decision TM-D1)

| Aspect                    | Open tour (today)                                   | Private trip (Proposed)                                                    |
| ------------------------- | --------------------------------------------------- | -------------------------------------------------------------------------- |
| Who it is for             | People who want companions they do not know yet     | Friends, family, classmates who already know each other                    |
| Who may create            | Verified Member, 18+                                | Member with verified email (TM-D1 asks whether 18+ is still required)      |
| Who may join              | Verified Members who pass the policy, with approval | People invited by link or by an organiser; acceptance is the approval      |
| Listed in Find Tours      | Yes (except Invite only)                            | Never                                                                      |
| Minimum, deadline, auto-cancel | Required                                       | Not used; the trip is Confirmed when the creator says so (TM-D1)           |
| Native chat               | Yes, after confirmation                             | TM-D7: native chat, or decision tools only plus an optional external link   |
| Safety module             | Yes                                                 | Yes                                                                        |
| Ledger                    | Opens at confirmation                               | Opens at creation (Proposed)                                               |
| Upgrade path              | Not applicable                                      | A private trip can become an open tour only if every current member is a Verified Member |

Why this matters: today five classmates planning a weekend in Sreemangal must each pass ID and selfie verification, set
a recruitment deadline at least 24 hours before the start, and wait for automatic confirmation. That is the right rule
for strangers and the wrong rule for friends. The standalone ledger already serves friend groups for money
(`kind = STANDALONE`), which shows the need.

### 5.3 Lifecycle (Implemented for open tours; VUI 7)

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> RECRUITING: publish (accept rules)
  DRAFT --> [*]: creator deletes
  RECRUITING --> CONFIRMED: approved seats reach minimum (same transaction)
  RECRUITING --> CANCELLED: deadline passed below minimum (scheduler)
  RECRUITING --> CANCELLED: creator or staff cancels
  CONFIRMED --> CANCELLED: creator or staff cancels, still At Risk 24 h before start
  CONFIRMED --> ONGOING: start date (scheduler)
  ONGOING --> COMPLETED: end date passed (scheduler)
  COMPLETED --> ARCHIVED: 90 days
  CANCELLED --> ARCHIVED: 90 days
```

Recruitment status (`OPEN`, `PAUSED`, `FULL`, `CLOSED`, `EXPIRED`) and the flags At Risk and Suspended are separate
from the lifecycle (VUI 7.2, 7.3; columns `recruitment`, `recruitment_choice`, `is_at_risk`, `suspended_at`).

For private trips (Proposed) the lifecycle is `DRAFT → CONFIRMED → ONGOING → COMPLETED → ARCHIVED`, with `CANCELLED`
from any live state. No `RECRUITING`, no At Risk.

---

## 6. User Journeys

### J1. A solo traveller joins an open tour (Implemented server, Partial UI)

```mermaid
sequenceDiagram
  actor S as Solo traveller
  participant W as PWA
  participant A as API
  participant O as Organiser
  S->>W: Open Tours
  W->>A: GET /tours/access
  A-->>W: NOT_VERIFIED
  S->>W: Complete verification (VSF), moderator approves
  S->>W: Find Tours (filters)
  W->>A: GET /tours/search
  A-->>W: cards with match score and reasons
  S->>W: Open summary, answer join question, Request to join
  W->>A: POST /tours/{id}/requests (Idempotency-Key)
  A-->>O: tour.request_received (in-app, email digest)
  O->>A: POST /tours/{id}/requests/{rid}/approve
  A->>A: lock tour, add member, seats reach minimum, CONFIRMED, open chat and ledger
  A-->>S: tour.request_approved, tour.confirmed
  S->>W: Workspace: chat, budget, safety unlocked
```

### J2. An organiser runs an open tour (Implemented server, Partial UI)

Create draft (wizard) → review advisories → publish → share code or link → review requests with match reasons →
approve → automatic confirmation → plan itinerary, pin announcements → collect emergency contacts (reminder 3 days
before start) → set meeting points → trip starts (Ongoing) → check-ins → trip ends (Completed) → settle the ledger →
archive after 90 days.

Edge cases the product must handle (all Implemented in the server): two organisers approving the last seat at once;
someone leaves after confirmation (At Risk, recruitment reopens if the deadline has not passed); the tour is still At
Risk 24 hours before the start (automatic cancel unless the minimum is lowered); dates change after people joined
(72-hour no-mark leave window); the creator leaves (must transfer or cancel); a member loses verification (membership
becomes Inactive, seat recalculated).

### J3. Friends plan a private trip (Proposed, TM-D1)

1. A member creates a private trip: title, destinations, dates, optional planner estimate (TM-F21).
2. The creator shares an invite link; friends sign in and accept; each acceptance adds a member.
3. A date poll (TM-F22) settles the dates; the creator confirms the trip.
4. The itinerary fills in; the estimate updates from it; bookings and checklist items are assigned.
5. During the trip everyone reads the itinerary, safety and destination pack offline; expenses go into the ledger.
6. After the trip balances settle; each member is invited to review places and post a field report.

### J4. During the trip with no signal (Partial)

Chat messages queue on the device and send once, in order, on reconnect (Implemented, `offline/tourChat.ts`). The
destination pack works offline (Implemented). The itinerary, meeting points and SOS contacts must also be readable
offline (Proposed: a workspace snapshot, frontend section 8). An SOS needs a connection; the SOS screen always shows
999 and the destination's contacts from the cached pack.

### J5. After the trip (Specified VUI S15; integration Proposed)

On `tour.completed` the member gets one notification: settle up, review the places you visited, share a dated field
report with the destination's community. Each action opens the existing module (ledger, review form, community
composer) pre-filled with the destination; TourMate stores nothing of those posts.

### J6. Staff handles a report (Implemented)

A member reports a tour, a member or a chat message → a `tour_report` or `chat_report` task appears in the staff Queue
with a context snapshot → a moderator claims it under a lease → dismisses, hides the message, restricts the user or
suspends the tour → the action is audited and appealable for 30 days. An SOS creates a `tour_safety` task that sorts
first and grants the safety queue 24 hours of access to that tour's Safety module.

---

## 7. Roles of Each Side (summary)

| Concern                                   | Frontend                                                          | Backend                                                            | External service                              |
| ----------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------ | --------------------------------------------- |
| Eligibility, permissions, state changes   | Shows what the server allows (`permissions`, `modules`)           | Decides everything; 404 for hidden tours                           | None                                          |
| Prices and estimates                      | Displays snapshots                                                | Planner engine computes; TourMate stores snapshots                 | None (Google Places only for live places)     |
| Money                                     | Ledger screens                                                    | Ledger engine; integer paisa                                      | None; payments happen outside Abhijatri       |
| Chat delivery                             | One WebSocket, offline outbox, cache of 500 messages per tour     | Ordered `seq`, idempotent `client_msg_id`, fan-out after commit    | Upstash Redis for cross-instance fan-out      |
| Notifications                             | SSE stream, notification list                                     | Outbox, rules, templates, email worker                             | Gmail SMTP (today); Web Push (Proposed)       |
| Verification evidence                     | Wizard, camera capture                                            | Sealed evidence, staff review                                      | Supabase Storage; SMS gateway (missing)       |
| Maps and places                           | Leaflet map tiles                                                 | Destination coordinates; places (Proposed)                         | Map tile provider; Google Places (optional)   |
| AI assistance (Proposed)                  | Assistant panel inside the trip                                   | Tool calls into the planner and destinations only                  | An LLM provider (TM-D6)                       |

---

## 8. Functional Requirements

Status is the state on `main` on 21 December 2026.

| ID       | Requirement                                                                                                     | Status      | Source              |
| -------- | --------------------------------------------------------------------------------------------------------------- | ----------- | ------------------- |
| FR-TM-01 | Only Verified Members aged 18+ can read or write open-tour data; others get 404 from every tour route           | Implemented | VUI 2.1, AC-01, AC-02 |
| FR-TM-02 | A tour cannot publish without a deadline at least 24 h before start, minimum 2 to 30, maximum ≤ 30              | Implemented | AC-03               |
| FR-TM-03 | Policy eligibility uses moderator-set attributes only, never client values                                       | Implemented | AC-04               |
| FR-TM-04 | Invite-only tours never appear in Find Tours; a code opens only the summary                                      | Implemented | AC-05               |
| FR-TM-05 | Confirmation happens in the approving transaction; chat, ledger and safety open; members notified                | Implemented | AC-06               |
| FR-TM-06 | Concurrent approvals never exceed capacity or confirm twice                                                      | Implemented (row lock + CHECK); **no automated concurrency test** | AC-07 |
| FR-TM-07 | At Risk handling and automatic cancellation rules                                                               | Implemented | AC-08, AC-09        |
| FR-TM-08 | Request limits, overlap and block rules                                                                         | Implemented | AC-10, AC-11        |
| FR-TM-09 | Code lookup throttling and regeneration                                                                         | Implemented | AC-12, AC-13        |
| FR-TM-10 | Removed members stop receiving chat within 5 s; offline messages deliver once, in order                          | Implemented server; client uses polling | AC-14, AC-15 |
| FR-TM-11 | Find People is opt-in and shows coarse fields only                                                              | Implemented | AC-16               |
| FR-TM-12 | Emergency contacts sealed, visible only Ongoing or SOS, deleted 30 days after the trip                           | Implemented | AC-17               |
| FR-TM-13 | Every staff action and break-glass view is audited                                                              | Implemented | AC-18               |
| FR-TM-14 | The tour Budget is the tour's ledger; settlements sum to zero; no payment account numbers stored                 | Implemented | AC-19, CSD          |
| FR-TM-15 | Every user-facing string is available in Bangla (default) and English                                            | **Partial** (most tour screens English-only) | Execution 2.8 |
| FR-TM-16 | Every retried write reuses one `Idempotency-Key` per user action                                                | **Partial** (tour client creates a new key per call) | API.md 3 |
| FR-TM-17 | Private trips with link invitations and creator confirmation                                                    | Proposed    | TM-D1               |
| FR-TM-18 | A trip can hold a planner estimate snapshot recalculated on request                                             | Proposed    | TM-D2               |
| FR-TM-19 | Members vote on candidate date ranges; the creator closes the poll and applies the result                       | Proposed    | Section 9.9         |
| FR-TM-20 | Bookings tracker items with owner, status and reference text (no payments)                                      | Proposed    | Section 9.9         |
| FR-TM-21 | Checklist items per trip, per member or shared                                                                  | Proposed    | Section 9.9         |
| FR-TM-22 | Itinerary stops can link to a place with coordinates                                                             | Proposed    | TM-D5               |
| FR-TM-23 | On completion, members get one post-trip prompt linking to review, field report and settle-up                     | Proposed    | Section 9.11        |
| FR-TM-24 | Safety-critical events (SOS, confirmation, cancellation) reach a closed app via Web Push where permitted          | Proposed    | Section 9.13        |

---

## 9. Feature Behaviour

Rules already written in VUI, VUA, VSF or CSD are referenced, not repeated.

### 9.1 Access gate and landing (TM-F01, Implemented)

`GET /tours/access` returns `{access, reason}` with `reason` in `FEATURE_OFF`, `NOT_VERIFIED`, `UNDER_18`. The landing
page explains why and links to `/verify`. **Proposed:** a Guest sees a public explainer at `/tours` with no tour data
and a sign-in link; production feature flags (`FEATURE_FLAGS`) stay off until the frontend acceptance in section 12
passes.

### 9.2 Creating a tour (TM-F04; rules VUI 5)

The server accepts every wizard field (`title`, `description`, `destinations[]`, `start_date`, `end_date`,
`recruit_deadline`, `min_members`, `max_members`, `policy`, `join_question`, `rules[]`, `custom_rules[]`,
`budget_min_bdt`, `budget_max_bdt`, `budget_includes[]`, `style`, `pace`, `transport`, `activities[]`,
`departure_city`, `meeting_area`, `itinerary_outline`). The product requires the five-step wizard with per-step draft
saving (VUI 5.1). The current single form must not hard-code rules and must send the deadline the user chose.

**Budget basis.** VUI 5.1 (amended by CSD AM-6) allows per person per day, per person per trip or group per trip. The
`tours` table stores only `budget_min_bdt` and `budget_max_bdt` with no basis column. TM-D8 decides whether to add a
basis column or fix the basis to per person per day.

### 9.3 Policies, lifecycle, joining, invitations, codes (TM-F05 to TM-F09, TM-F15 to TM-F17)

Implemented as VUI 6 to 8, 10 to 12. Product requirements on the user interface:

1. Decline reasons are chosen from the four server codes (`NOT_A_FIT`, `GROUP_COMPOSITION`, `DATES`, `OTHER`); removal
   reasons from five (`NO_SHOW`, `RULE_BREAK`, `SAFETY`, `PLAN_CHANGED`, `OTHER`).
2. The requester sees the join question, seats and (for Family tours) up to 4 named under-18 companions.
3. The organiser sees match reasons and whether the requester "can't be approved", never who blocked whom.
4. The 72-hour change window is shown to members with the before-and-after values.

### 9.4 Discovery and matching (TM-F08, TM-F15)

Implemented scoring (dates 30, budget 25, destinations 20, style 15, activities 10; missing parts rescaled). Product
requirements: all VUI 10.1 filters must reach the server (today 6 of 11 do, and `activity` is silently ignored,
backend 3.2); results page through `next_offset`; the score shows its reasons in the user's language.

**Cold start.** With five destinations and few verified users, Find Tours and Find People will often be empty. Empty
states must offer "Create a tour" and "Start a private trip" (Proposed). TM-D4 decides whether Find People ships in the
first release or waits for user density.

### 9.5 Workspace (TM-F10 to TM-F14)

Tabs: Overview, Tourmates, Itinerary, Discussion, Budget, Safety (VUI 13). The server returns `modules` (which tabs are
open) and `permissions` (which actions the viewer may take); the client must use both and never infer permissions.

### 9.6 Itinerary (TM-F11, API only)

Day-by-day items of kind `STOP`, `TRANSPORT`, `STAY`, `NOTE` with optional destination link, time and notes; organisers
replace the whole list (`PUT /tours/{id}/itinerary`); tourmates send suggestions that organisers accept or reject.
Required UI: day view, add/edit/reorder for organisers, suggestion form and review list.

### 9.7 Native chat (TM-F12)

Implemented server per VUI 14. Product requirement: the client uses the WebSocket gateway (`/api/v1/realtime`) for live
delivery, falls back to REST paging when the socket is down, and keeps the existing offline outbox.

### 9.8 Budget and expense splitting (TM-F13, Implemented)

The Budget tab is the tour's ledger (CSD; `GET /tours/{id}/budget` returns `ledger_id` and `locked`). The deprecated
tour expense routes (`POST /tours/{id}/expenses`, `PATCH /tours/{id}/expenses/{eid}`, `POST /tours/{id}/settlements`)
must not be used by any client and are scheduled for removal (backend 3.3). Planned budget comes from the tour's budget
range; actuals come from the ledger.

### 9.9 Planning tools (Proposed)

| Tool                | Behaviour                                                                                                                         |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Estimate (TM-F21)   | An organiser attaches a planner estimate (`POST /planner/estimates` inputs) to the trip; the server stores the snapshot; "Recalculate" refreshes it; members see total, per person, confidence and sources. Trip Briefs stay personal (TM-D2 decides whether a brief can be turned into a trip). |
| Date poll (TM-F22)  | Organiser proposes 2 to 5 date ranges; members vote yes, maybe, no; the organiser closes the poll and applies the winning range through the normal key-detail change rules. Open tours: only before publish. Private trips: any time before Ongoing. |
| Bookings (TM-F23)   | Items with kind (transport, stay, activity, other), title, assignee, status (`TODO`, `BOOKED`, `CANCELLED`), optional reference text and date. No prices, no payment data, no ticket images (TM-D10). |
| Checklist (TM-F24)  | Shared or per-member items with done state; organisers can start from a destination template (template content to be verified per destination, TM-D12). |

### 9.10 Destination information in a trip (Partial)

Implemented: each destination's current advisories appear in the summary; the SOS screen lists the destination's
emergency contacts. Proposed: itinerary stops link to places (TM-F25), which requires a places table with coordinates
(guide items today have none) and is blocked on the places decision recorded in Backend-Implemented 14.3.

### 9.11 Community and reviews (Proposed integration)

TourMate never writes community posts or reviews. On completion it sends one prompt with three links: settle the ledger,
review each destination (existing review form), post a dated field report (existing community composer). The community
and review modules keep their own moderation and eligibility rules. Blocks are one platform-wide list (`user_blocks`);
whether `/me/blocks` and the community block routes merge is Community decision D-03.

### 9.12 AI-assisted planning (Proposed, Phase R4, TM-D6)

Constraints that any design must meet:

1. The assistant drafts; a person decides. Nothing is saved without a member pressing Save.
2. Prices, advisories and contacts come only from platform data through server-side tool calls (planner, destinations).
   The assistant never states a price the planner did not return.
3. No personal data of other members is sent to the provider (names, contacts, safety data, chat).
4. Every output shows its sources and the date of the data.
5. Bangla and English output.

### 9.13 Notifications (TM-F19, TM-F27)

Implemented topics: `tour.published`, `request_received`, `request_approved`, `request_declined`, `request_closed`,
`request_expired`, `confirmed`, `at_risk`, `risk_cleared`, `at_risk_warning`, `key_details_changed`, `member_left`,
`member_removed`, `cancelled`, `started`, `starts_tomorrow`, `completed`, `invitation_received`,
`invitation_answered`, `checkin_requested`, `sos`, `contact_missing`, `suspended`, `restored`, `staff_reviewed`,
`sos_staff` (`backend/app/notify/registry.py`). Proposed: Web Push for `tour.sos`, `tour.confirmed`, `tour.cancelled`
and `tour.checkin_requested`; new topics for the Proposed planning tools.

### 9.14 Safety, trust, moderation and verification (Implemented)

Verification per VSF (moderator-approved identity, live selfie, phone, 18+). Safety per VUI 13.4. Tour Operations per
VUI 16 in `staff/src/screens/Tours.tsx` with inline reason panels, two-person cancellation of confirmed tours
(`tour_staff_actions`), and 60-minute break-glass grants. Open production gaps: no SMS gateway (phone codes
auto-verify), no KMS for envelope keys, no malware scanning (Backend-Implemented 8).

### 9.15 Offline (Partial)

| Data                          | Offline today                         | Required                                                                      |
| ----------------------------- | ------------------------------------- | ----------------------------------------------------------------------------- |
| Destination pack              | Yes                                   | Keep                                                                          |
| Chat (last 500 per tour)      | Yes (cache and outbox)                | Keep; use WebSocket when online                                               |
| Ledger                        | Yes (cache and outbox, CSD 15)        | Keep                                                                          |
| Workspace summary, itinerary, meeting points | No                     | Proposed snapshot store                                                       |
| Emergency contacts of others  | No                                    | Never cached on the device (privacy)                                         |

### 9.16 Bangladesh-first, ready for more countries

Implemented Bangladesh-first choices: Bangla default with English; BDT and integer paisa; Asia/Dhaka for every date
rule; Friday and Saturday weekend season factors in the planner; 999 and destination contacts on the SOS screen;
transport modes include launch.

Facts the product will rely on but that are **not verified yet** (TM-D12): permit and checkpoint rules in the Chittagong
Hill Tracts, guide requirements for specific trails, which ticket sellers (bus, rail, launch) allow deep links, seasonal
closures beyond those already in the advisory seed.

International readiness (Proposed design rules, no work now): currency and time zone stored per trip, not assumed;
destination country on destinations; strings through the existing `t(bn, en)` pattern extended to a locale key later;
phone numbers in E.164.

---

## 10. Non-Functional Requirements

| ID        | Area           | Requirement                                                                                                    | Status                                   |
| --------- | -------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------- |
| NFR-TM-01 | Performance    | p95 API latency under 400 ms for workspace, search and chat reads at 100 concurrent users                      | Not measured                             |
| NFR-TM-02 | Performance    | Tours route chunk under 60 KB gzip; first workspace render under 2.5 s on a throttled 3G profile               | Not measured                             |
| NFR-TM-03 | Realtime       | Chat message visible to other online members within 1 s at p95                                                  | Server ready; client polls every 5 s     |
| NFR-TM-04 | Availability   | Losing Redis loses no data; chat falls back to single-instance delivery                                         | Implemented (VUA 1.1)                    |
| NFR-TM-05 | Security       | Deny by default, 404 for hidden tours, CSRF on writes, `Cache-Control: no-store`                                | Implemented                              |
| NFR-TM-06 | Privacy        | Sealed companions, contacts and medical notes; deletion 30 days after the trip                                  | Implemented                              |
| NFR-TM-07 | Accessibility  | WCAG 2.2 AA; works at 360 px; keyboard and screen reader for every action                                       | Not verified for tour screens            |
| NFR-TM-08 | Localisation   | Every string in Bangla and English; numbers and dates per language                                              | Partial                                  |
| NFR-TM-09 | Offline        | Section 9.15                                                                                                    | Partial                                  |
| NFR-TM-10 | Reliability    | Every retryable write idempotent; scheduler jobs idempotent and keyed                                           | Server implemented; client partial       |
| NFR-TM-11 | Observability  | Structured logs, audit events and ops counters for tour abuse signals                                           | Implemented (abuse signals, audit)       |
| NFR-TM-12 | Scalability    | Search and scheduler stay correct and under budget at 10,000 active tours                                       | At risk: search loads 500 candidates and scores in Python; scheduler scans up to 1,000 tours per tick (backend 3.2) |
| NFR-TM-13 | Testability    | Every acceptance criterion has an automated test                                                                | Partial: 7 tests in `backend/tests/test_tours.py`; no frontend tour tests |

---

## 11. Dependencies and Priorities

```mermaid
flowchart TD
  V[Verification live with SMS gateway] --> F1[Frontend R0: real Tours UI]
  F1 --> FLAG[Production feature flags on]
  F1 --> R1[R1: private trips, date poll, estimate]
  P[Places decision TM-D5] --> R2[R2: places and itinerary builder]
  R1 --> R2
  R2 --> R3[R3: post-trip loop, Web Push, bookings, checklist]
  R3 --> R4[R4: AI assistant, hosted tours with Vendors]
```

### 11.1 Roadmap (Proposed, TM-D3)

| Phase | Content                                                                                                                          | Exit criteria                                                                  |
| ----- | -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| R0    | Frontend on existing APIs: wizard, workspace tabs complete, WebSocket chat, Bangla strings, idempotent writes, fix search filters | Section 12 acceptance AC-TM-01 to AC-TM-10 pass; flags on in staging            |
| R1    | Private trips, date poll, estimate in a trip, Trip Brief link (subject to TM-D1, TM-D2)                                          | AC-TM-11 to AC-TM-14                                                           |
| R2    | Places and itinerary builder; estimate from itinerary                                                                            | AC-TM-15, AC-TM-16                                                             |
| R3    | Post-trip loop, Web Push, bookings, checklist, calendar export                                                                   | AC-TM-17 to AC-TM-20                                                           |
| R4    | AI assistant; hosted tours with Vendors; chat media and polls; Find People if deferred                                           | Separate acceptance once TM-D6 and TM-D9 are decided                           |

`Docs/Execution.md` still sets a development freeze on 3 January 2027. The owner has said the old semester scope is not
binding (6 November 2026), so the freeze is used only as a checkpoint at the end of R0 unless TM-D3 decides otherwise.

### 11.2 MVP versus later

**MVP (first public release):** TM-F01 to TM-F14, TM-F16 to TM-F19 complete in the UI; TM-F20 to TM-F22 if TM-D1 and
TM-D2 are approved. **Later:** TM-F15 (if deferred), TM-F23 to TM-F32.

---

## 12. Acceptance Criteria

The VUI criteria AC-01 to AC-19 remain in force. New criteria:

| ID        | Criterion                                                                                                                         |
| --------- | --------------------------------------------------------------------------------------------------------------------------------- |
| AC-TM-01  | The create wizard sends every field of section 9.2 the user filled; a tour created with a chosen deadline stores that deadline.   |
| AC-TM-02  | No tour screen uses `window.prompt`, `window.confirm` or `window.alert`.                                                           |
| AC-TM-03  | With the Bangla language selected, no English string appears on any tour screen (automated string scan plus manual pass).          |
| AC-TM-04  | Pressing a write button twice, or retrying after a lost response, produces one server change (same `Idempotency-Key`).           |
| AC-TM-05  | A message sent by one online member appears for another online member within 1 s at p95 without polling.                          |
| AC-TM-06  | Every Find Tours filter in VUI 10.1 changes the results as described; results page beyond 20 items.                                |
| AC-TM-07  | An organiser can approve, decline with a listed reason, remove with a listed reason, appoint and remove co-organizers, transfer ownership, pause/close/reopen recruitment, lower the minimum and regenerate the code from the UI. |
| AC-TM-08  | Organisers can add, edit, reorder and delete itinerary items; tourmates can suggest and organisers can accept or reject.          |
| AC-TM-09  | The workspace, itinerary and meeting points are readable offline after one online visit; other members' emergency details are never stored on the device. |
| AC-TM-10  | Every tour screen passes WCAG 2.2 AA automated checks and works at 360 px width.                                                   |
| AC-TM-11  | (If TM-D1 approved) A member without identity verification can create a private trip and invite friends by link; the trip never appears in Find Tours. |
| AC-TM-12  | (If TM-D1 approved) A private trip can become an open tour only when every member is a Verified Member aged 18+.                  |
| AC-TM-13  | A trip estimate snapshot reads the same after catalogue prices change until "Recalculate" is pressed.                             |
| AC-TM-14  | A date poll's applied range follows the key-detail change rules (VUI 7.6) for open tours.                                          |
| AC-TM-15  | An itinerary stop linked to a place shows its coordinates on the map offline when the destination pack is downloaded.            |
| AC-TM-16  | Changing the itinerary marks the estimate "out of date" until recalculated.                                                        |
| AC-TM-17  | On completion each member receives exactly one post-trip prompt.                                                                   |
| AC-TM-18  | With push permission granted, an SOS reaches a member whose app is closed within 30 s at p95.                                     |
| AC-TM-19  | Bookings and checklist items never accept payment card, bank or mobile-wallet account numbers (pattern check).                     |
| AC-TM-20  | Calendar export produces a valid `.ics` file in Asia/Dhaka time.                                                                   |

---

## 13. Integration Contracts

| Contract                     | Direction            | Mechanism                                                                                   | Status      |
| ---------------------------- | -------------------- | ------------------------------------------------------------------------------------------- | ----------- |
| Tour ↔ ledger                | Tours calls ledgers  | `app/ledgers/tour_link.sync_tour` in the same transaction, lock order tour then ledger      | Implemented |
| Tour → verification          | Read                 | `verification_attributes`, `is_verified_member`                                             | Implemented |
| Tour → destinations          | Read                 | Destinations, advisories, contacts                                                          | Implemented |
| Tour → moderation            | Write tasks, cases   | Queue tasks `tour_report`, `chat_report`, `tour_safety`; sanctions `tourmate_restriction`   | Implemented |
| Tour → notifications         | Write outbox         | `outbox_events` topics `tour.*`                                                             | Implemented |
| Tour → planner (Proposed)    | Call                 | Planner service function returns an estimate; TourMate stores the snapshot                  | Proposed    |
| Tour → community, reviews (Proposed) | Link only    | Deep links with destination id; no data written by TourMate                                 | Proposed    |

---

## 14. Known Discrepancies Found in the Audit

| #  | Finding                                                                                                                                           | Effect                                                     | Action                                   |
| -- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- | ---------------------------------------- |
| 1  | `Docs/Decisions.md` on `main` has no "2026-11-06 Verified Members, TourMates and scope" entry; the decisions exist only in VUI 18 and an older copy outside the repository | The tour decisions are not in the decision log            | Restore the entry (separate PR, TM-D13)  |
| 2  | `Features/Community.md` lines 9 to 11 say the Proposal excludes group tours and point to `Features/Tourmates.md`, which never existed               | Stale cross-reference                                      | Correct in a separate PR                 |
| 3  | `Docs/api/API.md` section 10 lists tour paths only, with no request or response shapes; tour routes take untyped `dict` bodies                    | No machine-checked contract for the frontend               | Backend 5 documents the contract; typed schemas proposed (backend 3.1, C-01) |
| 4  | Tours use `If-Match` for concurrency; reviews, ledgers and community use `expected_version` in the body                                           | Two conventions                                            | TM-D14                                   |
| 5  | Search route forwards `activity` but the service reads `activities`; budget, size, seats-left, starts-within and `q` filters are implemented in the service but not exposed by the route | Filters silently ignored                                   | Backend fix in R0                        |
| 6  | `Docs/Architecture.md` (16 Oct 2026) says Render and "Redis only for counters"; the code uses Railway and Redis for chat fan-out too              | Stale architecture snapshot                                | Separate doc update                      |

---

## 15. Open Decisions

None of these is settled by this document.

| ID     | Question                                                                                                  | Recommendation                                                                                       |
| ------ | --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| TM-D1  | Add private trips (section 5.2)? Who may create them (Member or Verified Member)? Is 18+ still required?  | Yes; Member with verified email; keep 18+ for creators, allow invited under-18 only as companions    |
| TM-D2  | Can a Trip Brief become a trip, or does a trip only carry its own estimate snapshot?                      | Trip carries its own snapshot; offer "Start a trip from this brief" that copies inputs               |
| TM-D3  | Roadmap and dates (section 11.1); does the 3 January 2027 freeze still apply?                            | Treat 3 January as the R0 checkpoint                                                                 |
| TM-D4  | Ship Find People in the first release or after user density?                                             | Hide the UI until at least 200 opted-in Verified Members; keep the API                               |
| TM-D5  | Places model: new `places` table, or coordinates on guide items?                                          | New `places` table owned by Destinations                                                             |
| TM-D6  | AI assistant: provider, data boundaries, cost ceiling, phase                                              | Phase R4, server-side tools only, behind a flag                                                      |
| TM-D7  | Native chat for private trips, or decision tools plus an optional external group link?                   | Same native chat (already built); keep the external link optional with its warning. **Built 26 Dec 2026 (#316).** |
| TM-D8  | Budget basis on tours: add a basis column or fix per person per day?                                      | Add `budget_basis` matching CSD CS-05                                                                |
| TM-D9  | Outbound booking links and hosted tours: which providers, and does this wait for Vendors (step 13)?        | Links in R3 after verifying providers; hosted tours wait for Vendors                                 |
| TM-D10 | May bookings store ticket images or PDFs?                                                                 | No in R3 (privacy and storage cost)                                                                  |
| TM-D11 | Where do feature specs live: `Features/` or `Docs/Features/`?                                             | Pick one and move the other in a separate PR                                                         |
| TM-D12 | Bangladesh facts in section 9.16 need a verified source before they appear in the product                 | Research task with sources and dates, like the planner price research                               |
| TM-D13 | Restore the missing 2026-11-06 TourMate entry in `Docs/Decisions.md`?                                     | Yes, in a separate PR                                                                                |
| TM-D14 | One concurrency convention (`If-Match` header or `expected_version` body)?                                | Accept both on tour routes for one release, then `expected_version` only                             |
