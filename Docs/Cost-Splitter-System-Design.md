# Abhijatri Cost Splitter: Competitor Research, Audit and System Design

**Status:** Proposed design, 13 December 2026. Not approved. Nothing in this document is implemented unless section 3 says it already exists.
**Feature:** S11 "Budget tracking" of `Features/Verified Users Interface.md` (section 13.3), here called the **Cost Splitter** (Bangla: খরচ ভাগাভাগি). The tab keeps its existing name, **Budget** (বাজেট).
**Builds on (read first):** `Features/Verified Users Interface.md` 13.1 to 13.3, `Features/Verified Users Interface Architechture.md` 4, 5.5, 6.3, 6.4 and 12, `Features/Cost-Planner.md` (frozen rules `planner-rules-1.0.0`), `Docs/api/API.md` 1 to 3 and 5.24, `Features/Platform-Foundation.md` 11.3, `Docs/Offline-Frontend-Guideline.md`, `Docs/Design.md`, `Docs/UI-Architecture.md`, `Docs/Decisions.md`.
**Code read:** `backend/app/tours/workspace.py`, `backend/app/tours/models.py`, `backend/app/tours/routes.py`, `backend/app/tours/policy.py`, `backend/app/idempotency.py`, `backend/app/planner/` (engine, briefs, schemas), `backend/app/notify/registry.py`, `frontend/src/pages/ToursPage.tsx`, `frontend/src/api/tours.ts`, `frontend/src/offline/db.ts`, `frontend/src/offline/tourChat.ts`, `frontend/src/utils/format.ts`.
**Relationship to existing documents:** this is the detailed specification for S11. It does not replace `Features/Verified Users Interface.md` 13.3, which stays the summary. Where this design changes a rule of that section, section 7.9 lists the amendment for the owner to approve. No other file was changed.

### How to read the labels

| Label | Meaning |
|---|---|
| **[V]** | Verified fact: checked in this repository or in an official product page, store listing or help article (link given). |
| **[R]** | Reported by users (store review, forum). Real report, not independently reproduced. |
| **[D]** | Product-design weakness: our judgement of a design choice that is documented. |
| **[F]** | Restricted to a paid plan, according to the vendor's own listing. |
| **[I]** | Inferred: a likely weakness reasoned from observed behaviour, not confirmed. |
| **[A]** | Assumption made by this design. Listed again in section 19.4. |
| **[Rec]** | Recommendation of this design. |

---

## 1. Executive Summary

**The most important finding is that Abhijatri already has a cost splitter.** [V] The Tour Workspace "Budget" tab (S11) is implemented in `backend/app/tours/workspace.py` with tables `expenses`, `expense_shares`, `expense_history` and `settlements` (migration `0024`), integer-paisa money, a deferred trigger that forces shares to add up to the amount, a greedy "who owes whom" calculation, and an idempotent `POST /tours/{public_id}/expenses`. A minimal `BudgetTab` exists in `frontend/src/pages/ToursPage.tsx:175`. A separate, frozen, deterministic **Cost Planner** (`Features/Cost-Planner.md`, `backend/app/planner/`) produces pre-trip estimates and saves them as Trip Briefs.

So this design **does not create a new module or a new service.** It turns the existing Budget module into a complete cost splitter, fixes the defects found in it (section 3.3), and connects it to the Cost Planner by **reading a saved estimate snapshot**, never by re-estimating (section 16).

What competitors teach (section 4 and 5):

- Every serious product supports equal, unequal and weighted splits, and most minimise the number of repayments. These are table stakes. [V]
- The recurring complaints are paywalls on basic use (Splitwise's daily expense limit), data loss on device or account change, and confusing "simplified" debts that do not match who actually paid whom. [R]
- None of the six products studied ties actual group spending to a **sourced, explainable pre-trip estimate**, works **Bangla-first**, or is designed around **bKash, Nagad and cash** settlement habits. Wanderlog and TravelSpend have budgets, but the budget is a number the user types. [V]/[I]

**Positioning:** *the group trip ledger that starts from an honest Bangladeshi estimate, works on a weak network, explains every taka in Bangla, and never touches your money.*

Key decisions (details in the sections named):

| # | Decision | Section |
|---|---|---|
| K1 | Extend the existing `tours` workspace Budget module inside the FastAPI modular monolith. No new service, no new datastore. | 10 |
| K2 | Keep money in integer minor units (`BIGINT` paisa). Parse input as decimal strings, never floats. Record the deviation from PF 11.3 (`NUMERIC(14,2)`) as a decision. | 11.3 |
| K3 | Add a participant table so history survives members leaving or deleting their accounts. | 11 |
| K4 | Split methods: equal, exact amounts, percentage, shares (weights); multiple payers. One allocation routine (largest remainder) with a rotating, explainable tie-break for the odd paisa. | 13 |
| K5 | Settlement suggestions: exact minimum number of transfers for up to 16 people with a non-zero balance, greedy above that; deterministic. Suggestions are derived, never stored. | 13.7 |
| K6 | A settlement recorded by the payer is *pending* until the receiver confirms; one recorded by the receiver counts at once. Abhijatri never moves money. | 13.8 |
| K7 | Budget comparison uses the tour's planned range and, optionally, an imported Trip Brief **snapshot**. Category mapping is fixed. The planner engine is never called by the splitter. | 16 |
| K8 | Offline: device ledger cache plus an outbox with client-generated ids, stable idempotency keys and per-expense versions; replay on reconnect while the app is open. | 15 |
| K9 | BDT is the only ledger currency. Foreign-currency entry (Phase 5) stores the original amount, rate, source and time, frozen at entry. | 7.5 |

---

## 2. Product Objectives

| ID | Objective | Measure of success (proposed) |
|---|---|---|
| O-1 | A traveller records a shared expense in under 15 seconds on a phone. | Median time from tapping "Add expense" to saved, measured in usability tests with 5 travellers. |
| O-2 | Everyone in a tour can see, in Bangla, who owes whom and **why**. | Every suggested transfer opens an explanation that adds up to the paisa (section 13.6). |
| O-3 | Balances are always exactly consistent. | Invariant tests: balances sum to zero; shares and payers add up; no float arithmetic anywhere (section 18). |
| O-4 | Recording works with no network and never duplicates. | Offline test group X (section 18.7) passes on a throttled Android phone. |
| O-5 | Actual spending can be compared with the Cost Planner estimate without re-estimating. | Comparison view for a tour linked to a Trip Brief shows estimate range, actual, remaining, per person. |
| O-6 | Abhijatri never moves, holds or requests money and never stores payment account numbers (SRS C3, C8; VUI 13.3.5). | Security review checklist item; no payment field in any schema. |
| O-7 | No paywall on recording expenses or settling up. | Product rule. |

Non-objectives: payment processing, wallet top-ups, bank or bKash API integration, receipt OCR in the MVP, itinerary planning (owned by the Itinerary tab), price estimation (owned by the Cost Planner).

---

## 3. Existing System Audit Findings

### 3.1 Which document was treated as the audit report

The repository has no document titled "audit report". The closest is **`Docs/ISSUES_M1_FRONTEND.md`** ("M1 Frontend UI Issues Tracker", audit date 5 December 2026, 55 issues). [V] It **explicitly excludes** `ToursPage`, `PlannerPage` and `SavedTripsPage` from scope, so it contains no finding about the Budget tab. It is used here as the primary input for **cross-cutting UI rules** that the Cost Splitter must not repeat. The backend audit of the Budget module in section 3.3 was done for this document, because no existing audit covers it.

| Audit finding (ISSUES_M1_FRONTEND) | Rule this design adopts |
|---|---|
| M1-23 raw English enum identifiers rendered in Bangla UI | Categories, methods and states always come with `bn`/`en` labels from the server (section 12). |
| M1-26 Latin digits in Bangla mode | All money and counts go through `formatNumber`/`localDigits` (`frontend/src/utils/format.ts`). |
| M1-27, M1-28 missing `lang` attributes | User-entered descriptions carry the `lang` of their detected language; fallback text uses `pickLang`. |
| M1-37 double-click duplicates rows | Save buttons disable on submit; every create carries a client id (section 15.4). |
| M1-46 touch targets under 44 px | 44 × 44 px minimum on every control (Design.md 5.1, 6). |
| M1-22, M1-37, M1-43 missing loading, retry and error states | Every screen in section 8 defines empty, loading, success and error states. |
| M1-25 WCAG AA contrast failures | Owed / owing never shown by colour alone; text labels "you owe" / "owed to you". |

### 3.2 What already exists and is reused

| Area | Existing asset | Status | Reuse |
|---|---|---|---|
| Backend framework | FastAPI modular monolith, SQLAlchemy 2, Alembic, Supabase Postgres, Upstash Redis | Built [V] | As is. |
| Tours module | `backend/app/tours/` (tours, members, roles, lifecycle, `policy.can`, `locked_tour`) | Built [V] | Ledger lives in this module. |
| Budget data | `expenses`, `expense_shares` (+ deferred sum trigger), `expense_history`, `settlements` (`backend/app/tours/models.py:398-475`) | Built [V] | Extended, not replaced (section 11). |
| Budget API | `GET /tours/{id}/budget`, `POST /tours/{id}/expenses`, `PATCH /tours/{id}/expenses/{eid}`, `POST /tours/{id}/settlements` (`backend/app/tours/routes.py:444-467`) | Built [V] | Kept; additive changes (section 12). |
| Permissions | `expense.add` for CREATOR, CO_ORGANIZER, TOURMATE (`policy.py:209`) | Built [V] | Extended with ledger actions (section 14.2). |
| Idempotency | `request_idempotency`, `Endpoint.TOUR_EXPENSE` (`backend/app/idempotency.py:86`), 72 h replay | Built [V] | Used for every ledger write. |
| Optimistic concurrency | `expenses.version`, `expected_version`, `409 STALE_VERSION` | Built [V] | Made mandatory on edits. |
| Planner | `backend/app/planner/engine.py`, frozen rules, `POST /planner/estimates`, Trip Briefs with full estimate snapshot (`trip_briefs.estimate` JSONB) | Built [V] | Read-only source of the planned budget (section 16). |
| Planned budget on tour | `tours.budget_min_bdt`, `budget_max_bdt`, `budget_includes` | Built [V] | Planned range in the comparison. |
| Notifications | Outbox + templates in `backend/app/notify/registry.py` (`tour.confirmed` already says the budget opens) | Built [V] | New ledger templates (section 10.9). |
| Audit | `audit_events` (append only), break-glass for staff (VUI 16.3) | Built [V] | Ledger events and staff access. |
| Frontend | React 18, Vite, Tailwind 4, Radix, `idb`, Workbox (`frontend/package.json`) | Built [V] | No new library is needed. |
| Offline | `abhijatri-offline` IndexedDB v3 with `chat_messages`, `chat_outbox`, `trip_briefs` stores; chat outbox with stable client ids (`frontend/src/offline/tourChat.ts`) | Built [V] | Same pattern for the ledger outbox. |
| Media | Signed upload intent, quarantine, re-encode without EXIF (`backend/app/media.py`) | Built for reviews [V] | Receipt photos (Phase 5). |

### 3.3 Defects and gaps in the current Budget module

Found by reading the code on 13 December 2026. File and line refer to that reading.

| # | Finding | Evidence | Severity | Fixed in |
|---|---|---|---|---|
| B1 | Amounts are parsed with `float`: `int(round(float(raw_amount) * 100))`. This breaks the PF 11.3 rule that binary floating point is never used for money, silently rounds inputs with more than 2 decimals (`"10.005"` is accepted) and accepts exponent text such as `"1e3"`. | `workspace.py:191`, `:235`; `ToursPage.tsx:178` sends `Number(amount)` | High | Phase 1 |
| B2 | The frontend creates a **new** `Idempotency-Key` for every call (`crypto.randomUUID()` inside `write`). A retry after a lost response therefore creates a second expense. | `frontend/src/api/tours.ts:53` | High | Phase 1 |
| B3 | A settlement can only be recorded to someone the current suggestion lists (`MORE_THAN_OWED` otherwise). A member who already paid a different person by bKash cannot record it. Settlements also have no idempotency key. | `workspace.py:320-330`, `routes.py:464` | High | Phase 2 |
| B4 | `expenses.settled` is never set by anything, yet editing is blocked when it is true. The "edited until settled" rule (VUI 13.3.6) is therefore not enforced, and the flag is dead data. | `workspace.py:223`; no writer of `settled` | Medium | Phase 2 |
| B5 | Members who leave lose all access (`_active` requires `ACTIVE`), but their balance stays. They cannot see what they owe or record a payment; `settle` refuses a `to_user` who is not active. | `workspace.py:38`, `:323` | High | Phase 1 |
| B6 | Shares and payers reference `users.id` with `ON DELETE CASCADE`. Deleting an account deletes shares, which the sum trigger then rejects, or deletes whole expenses paid by that user and silently changes everyone's balance. | `models.py:410-428` | High | Phase 1 |
| B7 | Only equal split and exact shares exist; no percentage or weights; one payer only. | `workspace.py:168-180` | Feature gap | Phase 1 |
| B8 | The settlement suggestion is greedy and can use more transfers than necessary (example in 13.7.3), while VUI 13.3.3 promises "the fewest possible transfers". | `workspace.py:257-283` | Medium | Phase 2 |
| B9 | `assert sum(net.values()) == 0` disappears under `python -O`. The invariant must be a real check that fails the request and alerts. | `workspace.py:267` | Medium | Phase 2 |
| B10 | Budget view runs one query per expense for shares and history (N+1). Acceptable at 10 expenses, slow at 300 on a 3G phone. | `workspace.py:262`, `:291-296` | Low | Phase 2 |
| B11 | A locked Budget tab answers `CHAT_LOCKED` ("The discussion opens when the tour is confirmed"), so the user sees a message about chat. | `workspace.py:146`, `errors.py:100` | Low | Phase 1 |
| B12 | UI is English-only, category is hard-coded `OTHER`, no split choice, "Mark settled" always pays the full suggestion, no history, no edit, no delete, no loading or error states. | `ToursPage.tsx:175-178` | High (UX) | Phase 1 and 2 |
| B13 | The planned budget is only the tour's min and max BDT; nothing connects it to the Cost Planner, and the meaning (per person per day or per trip) is not stated in VUI step 5. The matching code compares it with a member's **daily** range (`search.py:188`) and the VUI example says "a day". | `service.py:219-228`, `search.py:188`, VUI line 327 | Medium | Phase 3 |
| B14 | Expense categories (`TRANSPORT, STAY, FOOD, ENTRY, OTHER`) differ from the planner's eight categories, so a category-level comparison is impossible today. | `models.py:404`, Cost-Planner 4 | Medium | Phase 3 |
| B15 | Money in the tours API is `amount_paisa` integers, while PF 11.3 asks for decimal strings with a currency code and the planner API uses decimal strings. Two money conventions in one API. | PF 11.3, API 5.24 | Low | Phase 1 (additive) |

### 3.4 Constraints this design must respect

1. **No money movement** and no payment account numbers (SRS C3, C8; VUI 13.3.5; Execution rule 11 keeps even the sandbox payment demo separate). [V]
2. **Cost Planner is frozen** (`planner-rules-1.0.0`); any change to its constants needs a version bump and an amended document (Cost-Planner 10). The splitter must not change it. [V]
3. **Planner responses carry no personal data** (Cost-Planner 15). Actual spending is personal and must not flow back into planner records automatically. [V]
4. **Budget opens at tour confirmation** (VUI 13.1). [V]
5. **Staff cannot read expenses as a routine**; only break-glass with a reason, 60 minutes, audited (VUI 16.3). [V]
6. **IndexedDB holds only listed kinds of data** and never a `no-store` response unless a decision allows it (Offline guideline 2.1 to 2.3, Security 7.4). Chat messages and Trip Briefs are already stored by explicit decision. [V]
7. **Bangla is the default**, Bangla digits in Bangla mode, fixed terms (UI-Architecture L7, L10). [V]
8. Supabase Auth is used through the API's cookie session; the browser talks only to the API (API 1.1). [V]

---

## 4. Competitor Research

Sources were read between 4 and 13 December 2026 (store listings and help pages are living documents; prices vary by country and the App Store listings do not say which price belongs to which period). Where a fact comes from a third-party article rather than the vendor, the row says so.

### 4.1 Splitwise

| Aspect | Finding | Label |
|---|---|---|
| Core | Groups and one-to-one balances; expenses, IOUs, comments, recurring bills, edit history, restore deleted groups and bills; phone and web. ([App Store](https://apps.apple.com/us/app/splitwise/id458023433)) | [V] |
| Expense entry and categories | Categories, multiple payers, split by item. | [V] |
| Split methods | Equal, unequal by percentages, shares or exact amounts, itemised. | [V] |
| Multi-currency | "100+ currencies"; **currency conversion** (Open Exchange Rates) is a Pro feature. | [V] [F] |
| Debt simplification | Optional per-group "Simplify debts". It never changes a person's total, only who pays whom; it re-runs on every new expense; it works within each currency separately; turning it off after payments were made can make earlier payments look misdirected. ([Splitwise help](https://kb.splitwise.com/balances-and-expenses/what-is-simplify-debts)) | [V] |
| Offline | "Support for offline entry". | [V] |
| Receipts | Receipt OCR, itemising and 10 GB receipt storage are Pro. | [F] |
| Collaboration | Cloud sync across members; settle up by recording cash or via integrations. | [V] |
| Pricing | Free with Splitwise Pro subscription; listing shows several prices ($2.99 to $39.99) without periods. | [V] |
| Free-plan limits | A daily cap on free expenses and a 10-second cooldown were reported at the end of 2023 ([IT Voice, 30 Dec 2023](https://www.itvoice.in/splitwise-has-introduced-restrictions-on-the-number-of-free-expenses-users-can-add)); reporters disagreed on the exact number (3 or 4). A 2025 App Store reviewer says the free account is "limited on the number of expenses it can enter per day". The vendor listing does not state the number. | [R] [F] |
| Complaints | "they paywalled nearly everything useful"; "charging users for absolutely everything drove each and every one of my friends away from the app"; no way to connect local payment options (App Store reviews, 2025). | [R] |
| Design weakness | A simplified debt can ask you to pay someone you never transacted with; Splitwise's own help page asks users to look at their total rather than per-person balances to avoid confusion. | [D] |

### 4.2 Tricount (bunq announced the acquisition in May 2022; the app now runs on bunq infrastructure)

| Aspect | Finding | Label |
|---|---|---|
| Core | Shared trip ledger, balances, payback suggestions, payment requests. ([features](https://www.tricount.com/en/features), [App Store](https://apps.apple.com/us/app/tricount/id349866256)) | [V] |
| Split methods | Equal and custom per-person amounts ("Fair splits, even for uneven amounts", built-in calculator). | [V] |
| Multi-currency | Each tricount has one currency; expenses in other currencies convert at a **daily market rate**. ([help](https://help.tricount.com/d/61447)) | [V] |
| Debt simplification | Suggests reimbursements, marked paid on the Balances screen; the listing does not claim a minimum-transfer algorithm. | [V] |
| Offline | Add expenses offline, sync later. | [V] |
| Receipts | Expense photos; no OCR described. | [V] |
| Group management | Up to 50 people per tricount; a removed participant can still settle but cannot add expenses. ([help](https://help.tricount.com/d/61447)) | [V] |
| Accounts | Joining a shared tricount now needs a login (v12.0.0 notes); runs on bunq infrastructure; bunq account linking to import card payments (v12.1, v12.6). | [V] |
| Pricing | Free, "no ads, no daily expense cap" ([features](https://www.tricount.com/en/features)); revenue comes from bunq card and eSIM offers. | [V] |
| Privacy | App privacy label: identifiers used to track; contact info and identifiers linked to the user, used for analytics and advertising. | [V] |
| Complaints | An update "completely erased all of the data from a weeklong trip"; the developer replied the data "wasn't uploaded to our servers" (Oct 2024). "Not having an export or big picture view of the expenses is becoming a dealbreaker" (Aug 2025). | [R] |
| Design weakness | Offline-first data that never reached the server can be lost on update or reinstall, and the user is not told. | [I] (from the 2024 report) |

### 4.3 Splid

| Aspect | Finding | Label |
|---|---|---|
| Core | Group bills, no registration, optional online sharing. ([App Store](https://apps.apple.com/gb/app/splid-split-group-bills/id991473495)) | [V] |
| Split methods | Unequal splits, multiple payers; reviewers mention shares and percentages. | [V]/[R] |
| Multi-currency | 150+ currencies with automatic conversion; rate source and timing not stated. | [V] |
| Debt simplification | "The easiest way to settle up" (fewest payments). | [V] |
| Offline | Fully offline groups; settle without internet; sync optional. | [V] |
| Pricing | Free with in-app purchases "Splid Plus" (£3.99) and "2 Groups" (£2.99); Excel export needs a purchase. Free-tier group limit not spelled out. | [V] [F] |
| Complaints and requests | Transactions show in logging order and their time cannot be edited (2019); requests for delete notifications, own identity, default payer, sorting, recurring expenses (2024). Rating 4.9 from about 2.7k. | [R] |
| Design weakness | No-account model is fast to start but ties identity to "who is who" picked by hand, which the 2024 request ("set their own identity") reflects. | [I] |

### 4.4 Settle Up

| Aspect | Finding | Label |
|---|---|---|
| Core | Groups, transactions, incomes, recurring transactions, import from Splitwise. ([App Store](https://apps.apple.com/app/id737534985), [tips](https://settleup.io/tips)) | [V] |
| Split methods | Even, **weights** (default weight per member, e.g. 2 for a couple), multiple payers. | [V] |
| Multi-currency | All currencies with daily rates from a Yahoo service; the rate is visible on the transaction and **editable**; an edited rate is reused for later transactions until reset. | [V] |
| Debt simplification | On by default, can be turned off per group to pay only direct debts. | [V] |
| Offline | Works offline, syncs when back online. | [V] |
| Group management | "Include this member in new transactions" switch keeps history when someone leaves; archive only when all debts are settled; only the owner restores. | [V] |
| Sharing | A browser link shows a group's balance without installing the app. | [V] |
| Pricing | Premium (ads removed, receipt photos, recurring and future expenses, custom categories, Excel export, statistics): $3.99 monthly, $19.99 yearly; **Group Premium** one-time for everyone in a group ($5.99 a week to $149.99 lifetime). | [V] [F] |
| Privacy | Privacy label says data may be used for tracking, analytics and advertising. | [V] |
| Complaints | Requests for fixed amounts that exclude a person and share adjustments, "developers would listen to this proposals" (2024); "the app looks a little dated" (2025). | [R] |

### 4.5 TravelSpend

| Aspect | Finding | Label |
|---|---|---|
| Core | Travel budget tracker with spending charts; split bills, balances, settle debts. ([App Store](https://apps.apple.com/us/app/id1434284824)) | [V] |
| Budget | User-set trip budget, visual spending against it. | [V] |
| Multi-currency | Any currency, converted automatically to a home currency. | [V] |
| Offline | "Works offline". | [V] |
| Collaboration | Share a budget with friends and family; real-time sync. | [V] |
| Pricing | Free "forever" with unlimited expenses; Premium ($4.99, $24.99, lifetime $59.99) adds feed reordering and long-trip metrics. | [V] [F] |
| Complaints | Could not log in after changing phones and risked losing trip history (Sep review); crashes and slow support replies (Oct 2025); request for a quick-add option (2022). | [R] |
| Design weakness | The budget is a single user-entered target; there is no source for the number and no per-category plan to compare with. | [D] |

### 4.6 Wanderlog (budgeting and expenses)

| Aspect | Finding | Label |
|---|---|---|
| Core | Trip planner (itinerary, maps, reservations) with "Set budget, track expenses, and split bills with a group". ([feature page](https://wanderlog.com/travel-budget-expense-splitting-app), [App Store](https://apps.apple.com/app/id1476732439)) | [V] |
| Expenses | Add and edit expenses, including offline in the mobile apps; categories; breakdown by category and by day; foreign currency shown in home currency. | [V] |
| Split | Split with friends and see who owes whom; split types are not described. | [V] |
| Collaboration | Real-time collaborative editing of the trip. | [V] |
| Pricing | Free with Wanderlog Pro (annual and monthly plans); the listing names Google Maps export and Gmail linking as Pro, and does not say budgeting is Pro. | [V] |
| Complaints | A reviewer still kept "activities and costs in a Google sheets" (2022). Few reviews mention budgeting. | [R] |
| Design weakness | Budgeting is secondary to itinerary planning; settlement depth is not documented. | [I] |

### 4.7 Other relevant product: none added

Settle Up's group-level one-time purchase and Tricount's bank integration were the only business models materially different from Splitwise's. No other product added a capability Abhijatri should copy, so the list stays at six.

### 4.8 Bangladesh context

| Fact | Source | Label |
|---|---|---|
| Bangladesh handled about 8.61% of the world's daily mobile money transactions in 2024 and held about 238.68 million mobile money accounts in December 2024 (GSMA State of the Industry Report on Mobile Money 2025, reported with Bangladesh Bank data). | [The Business Standard, 24 Jul 2025](https://www.tbsnews.net/economy/bangladesh-handles-over-8-global-daily-mobile-money-transactions-2024-1196341) | [V] |
| Group trips are settled by mobile money (bKash, Nagad) and cash; the existing Budget notice already says so. | `workspace.py:313-316` | [V] |
| Many destinations (hill tracts, Sundarbans, haor) have weak or no mobile data; the platform's performance budget targets a mid-range Android phone on 3G. | VUI Architecture 12; PF 19 | [V] |

None of the six competitors names bKash or Nagad, offers a Bangla interface according to their listings, or uses BDT as anything more than one currency in a list. [I] (from the listings read; not every in-app language list was checked)

---

## 5. Comparative Evaluation Matrix

Scores are a judgement on a 1 to 5 scale from the sources above (5 = best). "?" means the sources do not say. The Abhijatri column shows **today's implementation** and, after the arrow, the **target** of this design.

| Dimension | Splitwise | Tricount | Splid | Settle Up | TravelSpend | Wanderlog | Abhijatri now → target |
|---|---|---|---|---|---|---|---|
| Ease of use (time to record) | 4, but free daily cap [R] | 5 | 5 | 4 | 4 | 3 | 2 → 5 |
| Group management | 5 | 4 (50 people) | 4 | 5 (include in new transactions) | 3 | 3 | 3 (tour members) → 5 |
| Split methods | 5 | 3 (equal, amounts) | 4 | 4 (weights, payers) | 3 | ? | 2 (equal, exact) → 5 |
| Debt simplification | 5 (optional) | 3 | 4 | 5 (default on, optional) | 3 | ? | 3 (greedy) → 5 (exact ≤ 16) |
| Multi-currency | 4 (conversion is Pro) | 4 (daily rate) | 4 | 5 (editable rate) | 4 | 3 | 1 (BDT only) → 3 (BDT ledger, frozen-rate entry) |
| Offline-first | 3 (offline entry) | 4 (data-loss report) | 5 | 4 | 4 | 4 | 1 (online only) → 4 |
| Collaboration | 5 | 4 | 3 (optional sync) | 4 | 4 | 5 | 3 → 4 |
| Transparency (why do I owe) | 3 (help page warns) | 3 | 3 | 3 | 3 | ? | 2 → 5 (explanation per transfer) |
| Budget integration | 2 (Pro charts) | 1 | 1 | 2 (statistics, Premium) | 4 (typed budget) | 3 | 1 → 5 (sourced estimate) |
| Travel suitability | 3 | 4 | 4 | 4 | 5 | 4 | 3 → 5 (tour lifecycle, safety, itinerary) |
| Bangladesh suitability | 2 | 2 | 2 | 2 | 2 | 2 | 3 (BDT, bKash notice) → 5 |
| Privacy | 3 | 2 (tracking label) | 4 (no account) | 2 (tracking label) | ? | ? | 4 → 5 (no ads, no tracking, no payment data) |

How to read the privacy scores: only Tricount and Settle Up publish privacy labels that mention tracking or advertising in the pages read. A "?" is not a criticism.

---

## 6. Competitor Weaknesses and Opportunities

### 6.1 Adopt

| What | From | Why |
|---|---|---|
| Equal, exact, percentage and share (weight) splits, multiple payers | Splitwise, Settle Up | Table stakes. [V] |
| Debt simplification on by default, never changing anyone's total | Settle Up, Splitwise | Fewer bKash transfers, each with a fee. [V] |
| "Include in new expenses" for people who left, history kept | Settle Up, Tricount | Exactly requirement A. [V] |
| Visible, editable exchange rate stored with the expense | Settle Up | Honest conversions. [V] |
| Offline entry with later sync | All six | Connectivity at Bangladeshi destinations. [V] |
| No daily cap, no paywall on recording or settling | Tricount, TravelSpend | Splitwise's cap is the most cited complaint. [R] |

### 6.2 Improve on

| Weakness seen | Abhijatri improvement |
|---|---|
| Simplified debts confuse people (Splitwise help page) [D] | Every suggested transfer has a paisa-exact "why" explanation; settlements can go to anyone, not only to the suggested person (fixes B3). |
| Unsynced offline data lost on update or reinstall (Tricount report) [R] | Visible "not yet saved to Abhijatri" count on every screen; storage persistence requested and its result shown honestly (PF 18.2); export of unsynced entries; a client id makes replays safe. |
| Budgets are a typed number (TravelSpend, Wanderlog) [D] | Planned budget comes from the tour's estimate range or a sourced, dated Cost Planner snapshot with its confidence label. |
| Locked-out ex-members (Abhijatri B5) | Former members keep read access to their own balance and can record and confirm payments until settled. |
| Anyone can say "I paid you" | Payer-recorded settlements wait for the receiver's confirmation (K6). |

### 6.3 Deliberately avoid

- **Moving or requesting money**, payment links that look like requests, or storing bKash numbers (SRS C3, C8). Users pay outside the app.
- **Ads, tracking SDKs or selling spending data.**
- **Receipt OCR in the MVP**: a heavy feature behind Splitwise's paywall that is not needed to split costs fairly. Plain photo attachment is enough (Phase 5).
- **Turning simplification off** in the MVP: Splitwise's help page shows that switching after payments causes confusion; explanations solve the same need.
- **Live currency feeds in the MVP**: domestic trips are BDT; a foreign feed adds a dependency and a privacy surface for little value.
- **A separate microservice or datastore** (VUI Architecture principle 5: modular monolith first).

### 6.4 Gaps nobody fills well

1. **Estimate to actual loop:** compare a sourced, per-category estimate with what the group actually spent, per category and per person.
2. **Bangla-first financial wording**, with Bangla digits and fixed terms.
3. **Trust in a group of strangers:** TourMate groups are verified adults who may not know each other; confirmation of settlements, an audit trail and dispute flags matter more than for friends.
4. **Optional, consented contribution of anonymised actual costs** to improve the planner's held-out validation (Cost-Planner 14), never automatic (Phase 5).

### 6.5 Positioning statement

> **For** verified travellers on Abhijatri group tours in Bangladesh, **the Cost Splitter is** a Bangla-first shared trip ledger **that** starts from an honest, sourced estimate, records spending even without a network, and shows exactly who owes whom and why. **Unlike** Splitwise, Tricount or TravelSpend, it has no expense cap or ads, settles in the way Bangladeshis actually pay (bKash, Nagad, cash) without ever touching the money, and measures the trip against a Cost Planner estimate rather than a number someone typed.

---

## 7. Abhijatri-Specific Product Requirements

IDs `CS-*` are new. "VUI" means `Features/Verified Users Interface.md`.

### 7.1 Trip and group management (A)

| ID | Requirement |
|---|---|
| CS-A1 | Every tour has exactly one ledger, created in the same transaction as tour confirmation (VUI 13.1, AC-06). The ledger is the existing Budget module; there is no separate "create expense group" step for a tour. |
| CS-A2 | Ledger participants are mirrored from tour membership: an approved member becomes an active participant; leaving or removal ends participation (`left_at`) but keeps the participant row. |
| CS-A3 | **Named companions** (VUI decision Q3: family = named under-18 companions in `tour_companions`) can be participants whose shares are **charged to their guardian** (`responsible_participant_id`). They never log in. |
| CS-A4 | **Invited people** become participants only after they accept a tour invitation and are approved (VUI 11). The splitter has no separate invite path for tours, which keeps TourMate's verification model intact. [Rec] Section 7.8 covers private ledgers for non-tour trips as an owner decision. |
| CS-A5 | Contributions and outstanding balances per participant are shown at all times (section 8, screens 4 and 7). |
| CS-A6 | Joining after expenses exist: the new participant is not added to earlier expenses. Organisers may edit an earlier expense to include them (logged). |
| CS-A7 | Leaving: allowed with a non-zero balance (leaving a tour must stay possible for safety). The participant keeps read-only access to the ledger summary and their own lines and can record or confirm settlements, until their balance is zero or 90 days after the tour ends, whichever is later. [A] |
| CS-A8 | Account deletion: the participant row keeps amounts and a neutral label "Former tourmate" (প্রাক্তন ট্যুরমেট); the user link and name are removed. Balances never change because someone deleted an account. |
| CS-A9 | Closing: organisers can close the ledger after the tour ends; a closed ledger is read-only. Closing with non-zero balances needs confirmation and shows the remaining debts. Reopen is creator-only and logged. Archiving follows the tour (VUI lifecycle `ARCHIVED`). |

### 7.2 Expense management (B)

| ID | Requirement |
|---|---|
| CS-B1 | Add, edit, delete (soft) and restore an expense; view the list, filters by category, payer, participant and day. |
| CS-B2 | Fields: description (2 to 200 chars, NFC), amount (BDT, > 0, at most ৳10,00,000.00 per expense, 2 decimals), date it was incurred (Asia/Dhaka, within tour dates ± 7 days), category (section 7.4), payers, participants and split, optional note (500 chars), optional receipt (Phase 5). |
| CS-B3 | Split methods: `EQUAL`, `EXACT`, `PERCENT`, `SHARES`; "custom" is `EXACT`. Defaults: equal among all active participants. |
| CS-B4 | Multiple payers, each with an exact amount; payers must add up to the amount. Default payer: the author. |
| CS-B5 | A participant can pay without participating (CS-B4 with zero share) and participate without paying. |
| CS-B6 | Every change produces an immutable history entry with before and after (existing `expense_history`) and a ledger event (section 10.10). History is visible to all participants (VUI 13.3.6). |
| CS-B7 | Authors edit their own expenses; organisers can edit or delete any expense (logged with the organiser named). [Rec; amends VUI 13.3.6, see 7.9] |
| CS-B8 | Any participant affected by an expense can **flag it** ("this looks wrong") with a reason; organisers resolve. A flag never changes balances by itself. |

### 7.3 Settlement engine (C)

| ID | Requirement |
|---|---|
| CS-C1 | Net balance per participant = paid − share + settlements sent − settlements received (confirmed only). |
| CS-C2 | Creditors (net > 0) and debtors (net < 0) are listed with amounts. |
| CS-C3 | Suggested transfers minimise the number of transfers (exact for ≤ 16 non-zero balances, greedy otherwise) and never change anyone's net. |
| CS-C4 | Each suggestion and each balance has an explanation down to the paisa. |
| CS-C5 | Integer paisa only; no floating point in the server, the client or the database. |
| CS-C6 | Rounding: largest remainder with a rotating tie-break; each expense's shares add up exactly; the explanation names who got the extra paisa. |
| CS-C7 | Settlements may be recorded between any two participants for any positive amount; an amount above the current debt shows a warning and creates a reverse balance if confirmed. |

### 7.4 Categories

The splitter adopts the **planner's eight categories** so the comparison is one to one (fixes B14): `intercity_transport`, `accommodation`, `food`, `local_transport`, `entry_fee`, `guide_permit`, `activity`, `other` (Cost-Planner 4). Labels come from the planner's bilingual category labels. The five legacy values stay valid for existing rows and map as in section 16.4.

### 7.5 Currency (E)

| ID | Requirement |
|---|---|
| CS-E1 | The ledger currency is **BDT** for every tour. Balances, transfers and comparisons are in BDT. |
| CS-E2 | Phase 1 to 4 accept BDT only. Phase 5 accepts a foreign amount: the original amount, currency (ISO 4217), its minor-unit exponent, the rate (BDT per 1 unit), the rate source (`manual` or a named reference) and the time the rate applied are stored, and the BDT amount is computed once, half up to the paisa. |
| CS-E3 | A stored rate never changes unless a person edits that expense; the edit is in the history. No background job re-converts. |
| CS-E4 | The suggested reference rate is optional; the traveller's own rate (money changer, card statement) wins. |

### 7.6 Offline (F)

| ID | Requirement |
|---|---|
| CS-F1 | The Budget tab opens offline from the last synced ledger copy on the device, with its age shown. |
| CS-F2 | Add, edit and delete expenses and record settlements offline; they queue in an outbox and are marked "Waiting to sync". |
| CS-F3 | Replays never duplicate: each new expense and settlement has a client id that the server stores with a unique constraint. |
| CS-F4 | Conflicts (an edit against a newer server version) are shown to the user with both versions; nothing is overwritten silently. |
| CS-F5 | A sync status is visible in the tab header at all times: synced (time), waiting (count), syncing, needs attention (count), offline. |

### 7.7 Collaboration (G)

| ID | Requirement |
|---|---|
| CS-G1 | All participants see all expenses, balances, settlements and history of their tour's ledger. |
| CS-G2 | Roles: Creator, Co-organizer, Tourmate, Former participant, Staff (break-glass only). Matrix in 14.2. |
| CS-G3 | All writes are serialised per ledger; edits use optimistic versions. |
| CS-G4 | Nobody can change another participant's shares or settlements without a role that allows it; every such change is attributed and notified. |

### 7.8 Owner decision: private ledgers outside TourMate

The prompt asks for "a shared expense group associated with a trip" with "registered and invited participants". In Abhijatri today, group trips are **Tours**, which require Verified Members. Friends who plan a trip with the Cost Planner and a **Trip Brief** have no shared ledger.

The data model in section 11 supports a ledger anchored either to a tour or to a Trip Brief (`expense_ledgers.tour_id` or `trip_brief_id`, exactly one). **Recommendation:** build tour ledgers in Phases 1 to 4; decide before Phase 5 whether ordinary Members may open a private ledger from a Trip Brief and invite other Members by link. That choice changes who can use the feature and needs its own safety review, so it is the owner's call. Nothing in Phases 1 to 4 depends on it.

### 7.9 Amendments this design asks the owner to approve

| # | Document and section | Current text | Proposed |
|---|---|---|---|
| AM-1 | VUI 13.3.6 | "Expenses can be edited by their author until settled" | Author or organiser can edit; there is no per-expense "settled" state, because settlement is against balances (B4). Every change is in the history and notified. |
| AM-2 | VUI 13.3.4 | "Members mark a balance as Settled themselves" | Payer records "I paid", receiver confirms; a receiver can record "I received" directly. |
| AM-3 | VUI 13.3.3 | "fewest possible transfers" | Exact minimum up to 16 non-zero balances; fewest found by the greedy method above that (minimum transfers is NP-hard; see 13.7). |
| AM-4 | PF 11.3 | `NUMERIC(14,2)` for money | Integer minor units in `BIGINT` for ledgers, already implemented in migration `0024`; API adds decimal strings with a currency code alongside `amount_paisa`. Record in `Decisions.md`. |
| AM-5 | Offline guideline 2.1, Security 7.4 | IndexedDB list of allowed data | Add "the member's own tour ledger and its outbox", cleared on sign-out and when access ends, like chat and Trip Briefs. |
| AM-6 | VUI step 5 | "Estimated budget per person, as a range in BDT" | State that the tour range is **per person per day** (as the matching code and the VUI example already treat it). [A] |
| AM-7 | VUI 13.1 | Budget opens at confirmation | Keep. Former participants keep read access as in CS-A7. |

---

## 8. UI/UX Specification

### 8.1 Design system rules applied

- **Theme:** the live palette of `Docs/Decisions.md` 2026-11-22: white and near-black with neutral greys, one grass-green accent (#3F7A2B light, #6FAF4F dark) for buttons, links and the current item; red only for errors and Delete; amber for warnings (offline, stale, unsynced). Design.md 2.1 and 2.2 are superseded and not used. [V]
- **Components:** existing shadcn/Radix primitives in `frontend/src/components/ui/` (`button`, `card`, `dialog` (native `<dialog>` since M1-02), `input`, `select`, `badge`, `separator`, `sonner` toasts) and shared states from `components/common/StatusViews.tsx` (loading, error with retry, empty). Lucide icons, no emoji (Design.md 1). [V]
- **Type:** Hind Siliguri titles, Noto Serif Bengali body, Inter only for Latin codes; amounts in Bangla mode use Bangla digits (M1-26). Amounts are shown as `৳১,২০০.০০` in Bangla and `৳1,200.00` in English, using the existing `formatNumber(value, language, 2)`. Lakh grouping (`১,০০,০০০`) follows the locale formatter. [Rec]
- **Owe and owed** are never colour-only: "আপনি দেবেন / You owe" and "আপনি পাবেন / You get back" labels, plus an arrow icon.
- **Touch targets** 44 × 44 px minimum; primary buttons pill-shaped (Design.md 5.1).
- **Fixed terms** (to be added to `Docs/UI-Architecture.md` 1.1 by the owner):

| English | Bangla | Rule |
|---|---|---|
| Expense | খরচ | One recorded spending |
| Paid by | পরিশোধ করেছেন | Payer(s) |
| Split | ভাগ | How an expense is divided |
| You owe | আপনি দেবেন | Net negative |
| You get back | আপনি পাবেন | Net positive |
| Settle up | হিসাব মেটান | Record a payment between two people |
| Settlement | পরিশোধ | A recorded payment |
| Waiting for confirmation | নিশ্চিতকরণের অপেক্ষায় | Payer-recorded settlement |
| Planned budget | পরিকল্পিত বাজেট | Tour range or Trip Brief snapshot |
| Waiting to sync | সিঙ্ক হওয়ার অপেক্ষায় | Item in the outbox |

### 8.2 Navigation

The Budget tab stays inside the tour workspace (`/tours/:publicId`, VUI 13.1). The current single-page tab becomes nested routes so that the browser Back button and deep links (from notifications) work:

| Route | Screen |
|---|---|
| `/tours/:publicId/budget` | 1 Dashboard (with 4 Overview and 8 Who owes whom as sections) |
| `/tours/:publicId/budget/expenses/new` | 5 Add expense (6 Split as a step) |
| `/tours/:publicId/budget/expenses/:expenseId` | 10 Expense details and history |
| `/tours/:publicId/budget/expenses/:expenseId/edit` | 5 Edit expense |
| `/tours/:publicId/budget/people/:participantId` | 7 Participant balance |
| `/tours/:publicId/budget/settle` | 9 Record settlement |
| `/tours/:publicId/budget/plan` | 11 Budget versus actual |
| `/tours/:publicId/budget/sync` | 12 Sync status |
| `/tours/:publicId/budget/people` | 3 Participants (organisers manage) |

Screen 2 (create group) is not a route for tours (CS-A1); it is the confirmation hand-off described below.

```mermaid
flowchart TD
    W["Tour workspace /tours/:publicId"] --> D["Budget dashboard"]
    D --> A["Add expense"]
    A --> S["Split step"]
    S --> R["Review and save"]
    R --> D
    D --> E["Expense details and history"]
    E --> ED["Edit expense"]
    ED --> D
    D --> P["Participant balance"]
    P --> ST["Record settlement"]
    D --> WO["Who owes whom"]
    WO --> ST
    ST --> D
    D --> BA["Budget versus actual"]
    D --> SY["Sync status"]
    D --> PM["Participants"]
```

### 8.3 Screen 1: Cost Splitter dashboard

| Item | Specification |
|---|---|
| Purpose | One glance: total spent, my position, what to do next. |
| Layout (mobile) | Sticky header: tour title, sync chip (screen 12). Card **My balance** (large amount, "You owe ৳1,350.00" or "You get back ৳1,950.00", button "Settle up"). Card **Trip total** (spent, planned range, small progress bar to screen 11). Section **Who owes whom** (screen 8, first 3 rows, "See all"). Section **Recent expenses** (10 rows, "See all"). Floating action button "Add expense" (bottom right, above the safe area). |
| Layout (desktop ≥ 1024 px) | Two columns: left 2/3 expense list with filters; right 1/3 My balance, Who owes whom, Budget card. |
| Information | Net per participant, transfers, totals, last sync time, count of items waiting to sync, flagged expenses count (organisers). |
| Primary action | Add expense. |
| Secondary | Settle up, Budget versus actual, Filters, Participants (organisers), Close ledger (organisers, after the tour ends). |
| Interactions | Pull to refresh (online); tapping a balance opens screen 7; tapping a transfer opens its explanation. |
| Empty | "No expenses yet. Add the first one: the bus, the hotel, a meal." with the notice "Abhijatri never moves money" and the Add button. |
| Loading | Skeleton cards (no spinner-only screen); cached copy shown immediately if present, with "Updating…". |
| Success | Toast after save: "Saved" or "Saved on this phone, will sync". |
| Error | `StatusViews` error with retry; if a cache exists, keep showing it with an amber "Couldn't update. Showing the copy from 14:05." |
| Locked (before confirmation) | Existing lock text "Opens when the tour is confirmed (N more tourmates needed)". Error code `MODULE_LOCKED` (B11). |
| Mobile specifics | FAB reachable by thumb; list virtualised above 100 rows; amounts right-aligned with tabular figures. |

### 8.4 Screen 2: Create expense group (tour confirmation hand-off)

| Item | Specification |
|---|---|
| Purpose | Tours do not need a create step; the ledger opens when the tour is confirmed (CS-A1). This screen is a **one-time welcome sheet** the first time a member opens the Budget tab. |
| Content | What the Cost Splitter does; "Abhijatri never moves money: pay each other by bKash, Nagad or cash and record it here"; the planned budget (screen 11 summary) and, for organisers, "Link a saved Trip Brief as the plan" (section 16.2). |
| Actions | Primary "Add first expense"; secondary "Link a Trip Brief" (organisers); "Don't show again". |
| States | Shown once per member per tour (flag in local storage, not server). |
| Private ledger | If the owner approves section 7.8, this becomes a real "Create ledger" form (title, Trip Brief, participants) in Phase 5. |

### 8.5 Screen 3: Participants

| Item | Specification |
|---|---|
| Purpose | See who is in the ledger; organisers manage companions and inclusion. |
| Layout | List: avatar initial, first name, role badge, verified badge, status (Active, Left on date, Former tourmate), net balance, "Included in new expenses" switch (organisers). Companions are indented under their guardian. |
| Actions | Organisers: add or remove a companion as a participant, switch default inclusion, set default weight (e.g. 2 for a guardian with a child; Settle Up's weight idea). Everyone: open a participant (screen 7). Inviting people stays in the Tourmates tab (VUI 11). |
| Empty | Not possible for a tour (at least the confirmed minimum). |
| Errors | `FORBIDDEN` for non-organisers' switches; `PARTICIPANT_INACTIVE` when including someone who left. |
| Mobile | Switches are full-row targets. |

### 8.6 Screen 4: Trip expense overview

| Item | Specification |
|---|---|
| Purpose | All expenses with totals by category, by day and by payer. |
| Layout | Segmented control: By day / By category / By person. Totals card at top. List grouped by section with sticky subheaders (day in Bangla date format). |
| Filters | Category, payer, "includes me", flagged, waiting to sync, deleted (shows soft-deleted with restore for author and organisers). |
| Actions | Open expense, add expense, export CSV (Phase 5). |
| Empty after filter | "No expenses match these filters" with "Clear filters". |
| Mobile | Filters in a bottom sheet; chips show active filters. |

### 8.7 Screen 5: Add or edit expense

| Item | Specification |
|---|---|
| Purpose | Record spending in under 15 seconds (O-1). |
| Layout (step 1, one screen) | Amount field first, large, numeric keypad, `inputmode="decimal"`, accepts Bangla and Latin digits, shows "৳". Description (with recent suggestions from this ledger). Category chips (8, most used first). Paid by (default: me; "Several people" opens payer rows). Date (default today, Asia/Dhaka). Split summary row: "Equally among 6 · Change". Save button. |
| Step 2 | Split configuration (screen 6) only when "Change" is tapped. |
| Validation (client and server) | Amount > 0, ≤ 2 decimals, ≤ ৳10,00,000; description 2 to 200; payers add up; split valid. Errors appear under the field, focus moves to the first error, `aria-describedby` set. |
| Edit mode | Same form, header "Edit expense", shows "Version 3 · last changed by Nila 14:05". Sends `expected_version`. On `409 STALE_VERSION` shows a comparison sheet: "Someone changed this expense. Theirs / Yours" with "Keep theirs" and "Apply mine again". |
| Delete | In edit mode, red text button, confirmation dialog stating balance impact ("Rafi's balance changes from +৳1,200 to ৳0"). Soft delete, restorable. |
| Offline | Save works; toast "Saved on this phone, will sync"; the row shows an amber "Waiting to sync" badge. |
| Success | Return to dashboard with the new row highlighted for 2 s (reduced motion: no animation). |
| Errors | Field errors from `field_errors`; network error queues the item (never loses input). |
| Mobile | Save button sticky above the keyboard; no horizontal scroll at 360 px. |

### 8.8 Screen 6: Split configuration

| Item | Specification |
|---|---|
| Purpose | Choose who shares and how. |
| Layout | Method tabs: Equal · Amounts · Percent · Shares. Participant rows with checkbox (included), name, input (hidden for Equal), computed share in BDT on the right. Footer: running total versus amount ("৳4,800.00 of ৳4,800.00 ✓" or "৳200.00 left to assign" in amber). |
| Equal | Checkboxes only; footer shows per-person amount and which person gets the extra paisa, if any. |
| Amounts | Inputs in BDT; "Fill the rest equally" helper. |
| Percent | Inputs with up to 2 decimals; must total 100.00%. |
| Shares | Integer steppers (0 to 99), default from each participant's default weight. |
| Interactions | Switching method keeps the included set; computed shares update live using the same TypeScript allocation routine as the server (section 10.1). |
| Errors | Save disabled until the footer is valid; message says exactly what is wrong. |
| Mobile | Steppers 44 px; numeric keypad. |

### 8.9 Screen 7: Individual participant balance

| Item | Specification |
|---|---|
| Purpose | Explain one person's position. |
| Layout | Header: name, net ("Gets back ৳1,950.00"). Breakdown card: Paid ৳4,800.00 − Share ৳2,850.00 + Sent ৳0.00 − Received ৳0.00 = +৳1,950.00. List of the expenses that make up "Share" with each share and method; list of settlements. |
| Actions | "Settle up with this person" (if a transfer between me and them exists or for any amount); "Copy summary" (plain text in the interface language, for pasting into chat or bKash reference). |
| States | Former participant shows a "Left on 14 Jan" badge; deleted account shows "Former tourmate". |
| Mobile | Breakdown equation stacks vertically below 400 px. |

### 8.10 Screen 8: Who owes whom

| Item | Specification |
|---|---|
| Purpose | The fewest payments that settle everyone. |
| Layout | Rows: "Dipu → Anika ৳1,350.00", my rows first and highlighted; a line "3 payments settle everyone (minimum)" or "(fewest found)" when the greedy fallback was used. Each row has "Why?" and, for rows involving me, "Record payment". |
| Why? | Bottom sheet with the explanation of section 13.6. |
| Pending | Payer-recorded settlements show "Waiting for Anika to confirm" and are not yet counted. |
| Empty | "Everyone is settled." |
| Mobile | Rows wrap; amounts never truncated. |

### 8.11 Screen 9: Record settlement

| Item | Specification |
|---|---|
| Purpose | Record a payment made outside Abhijatri. |
| Layout | Direction toggle "I paid" / "I received". Person picker (participants including former ones). Amount (prefilled with the suggested amount for that pair, editable). Method chips (bKash, Nagad, Rocket, Cash, Bank, Other: a label only, no account numbers; free text note up to 140 chars with a hint "Don't write account or PIN numbers"). Date. Save. |
| Rules | "I paid" → pending until the receiver confirms. "I received" → counted at once. Amount above the current debt shows: "This is ৳200.00 more than you owe Anika. She will owe you ৳200.00." |
| Receiver side | Notification and a banner on the dashboard: "Dipu says they paid you ৳1,350.00 by bKash. Confirm / Not received". "Not received" asks for an optional reason; the payer is notified. |
| Notice | The existing bilingual notice "Abhijatri never moves, holds or asks for money…" is always visible here. |
| Offline | Can be recorded offline; shown as "Waiting to sync". |
| Errors | `PARTICIPANT_NOT_FOUND`, `SETTLEMENT_SELF`, `LEDGER_CLOSED`. |

### 8.12 Screen 10: Expense history and details

| Item | Specification |
|---|---|
| Purpose | Full transparency for one expense. |
| Layout | Amount, description (with `lang`), category, date, payers, split table (method, inputs, computed shares, extra-paisa note), author, receipt (Phase 5), flag banner. Timeline of history: "Nila changed the amount from ৳2,400.00 to ৳2,600.00 · 15 Jan 14:05", with expandable before/after. |
| Actions | Edit and Delete (if allowed), Flag ("This looks wrong"), Restore (deleted; author or organiser). |
| States | Deleted expense shows a grey banner "Deleted by Rafi on 15 Jan" and is excluded from totals. |
| Errors | `NOT_FOUND` (also for expenses of another tour, never `403`). |

### 8.13 Screen 11: Budget versus actual

| Item | Specification |
|---|---|
| Purpose | Compare the plan with the spending (section 16). |
| Layout | Source line: "Plan: Trip Brief 'Cox's Bazar 3 days' · planner-rules-1.0.0 · priced 10 Nov · Confidence Medium" or "Plan: the tour's range ৳2,500 to ৳3,000 per person per day". Summary card: Planned (low / expected / high), Actual total, Remaining (expected − actual), Per person actual (average and mine). Category table: category, planned expected, actual, difference, bar. Warnings: "The estimate was for 4 people; this tour has 6." |
| Actions | Organisers: Link or change the Trip Brief, "Recalculate in the planner" (opens `/planner` prefilled; the planner creates a new brief; no recalculation here). |
| Empty | No plan: "No plan linked. The tour has no budget range." with a link to the planner. |
| Chart | Horizontal bars per category (planned range as a band, actual as a bar); readable without colour (values printed next to each bar). |
| Mobile | Table becomes cards per category. |

### 8.14 Screen 12: Offline and synchronisation status

| Item | Specification |
|---|---|
| Purpose | Make sync state visible and recoverable (CS-F5). |
| Header chip states | `Synced 14:05` (grey) · `Offline` (amber) · `3 waiting` (amber) · `Syncing…` (grey, spinner) · `1 needs attention` (red). Each is text plus icon. |
| Sync screen | Last successful sync; storage persistence status (granted or not, PF 18.2); list of outbox items with state (Waiting, Sending, Needs attention, Sent); per item: Retry, View, Discard (with confirmation; discarding never deletes server data); "Sync now"; "Export unsynced entries" (JSON download, for the Tricount-style data-loss case). |
| Needs attention | Shows the server's reason in the interface language (e.g. "This expense was deleted by Nila", "Amount must be at most 2 decimals") and the fix action. |
| Empty | "Everything is saved to Abhijatri." |

---

## 9. User Journeys

### 9.1 Journey 1: record a bus fare on the road (offline)

Anika (organiser) pays ৳3,600 for 4 bus tickets at the Sayedabad counter with no data signal.

```mermaid
sequenceDiagram
    actor Anika
    participant UI as Budget tab (PWA)
    participant IDB as IndexedDB outbox
    participant API as FastAPI /api/v1
    Anika->>UI: Add expense ৳3600, Bus, equal among 4
    UI->>UI: Validate, compute shares locally (900.00 each)
    UI->>IDB: Store op with client_id and idempotency key
    UI-->>Anika: Saved on this phone, will sync
    Note over UI: Chip shows 1 waiting
    UI->>API: (later, online) POST /tours/{id}/expenses with same key
    API-->>UI: 201 expense, ledger_seq 42
    UI->>IDB: Mark op sent, update cached ledger
    UI-->>Anika: Chip shows Synced 09:12
```

### 9.2 Journey 2: settle up by bKash

1. Dipu opens the dashboard: "You owe ৳1,350.00". Who owes whom says "Dipu → Anika ৳1,350.00".
2. Dipu sends ৳1,350 to Anika by bKash outside Abhijatri, taps "Record payment", picks bKash, saves.
3. The settlement is pending; Anika gets a notification "Dipu says they paid you ৳1,350.00 by bKash".
4. Anika taps Confirm. Both balances update; Who owes whom drops that row.

### 9.3 Journey 3: compare with the plan after the trip

1. Before the tour, Anika made a Trip Brief in the Cost Planner (4 people, standard tier, expected ৳36,560).
2. On confirmation she links it from the welcome sheet; the snapshot is copied into the ledger.
3. After the trip, the Budget versus actual screen shows, for example, actual ৳38,900 against the expected ৳36,560, with each category inside, above or below its planned range (illustrative figures).
4. With consent (Phase 5), she contributes the anonymised category totals to the planner's validation set.

### 9.4 Journey 4: a tourmate leaves halfway

Babu leaves on day 2 (safe checkout). He is a "Former participant": not included in new expenses, still sees his balance (+৳750.00) and can confirm Chandni's payment to him.

---

## 10. System Architecture

### 10.1 Principles

1. **Same service, same database.** The ledger stays in the `tours` module of the FastAPI monolith and in Supabase Postgres (VUI Architecture 1 and 4). Redis is not used for ledger data.
2. **A pure calculation core.** Split allocation, net balances, transfer minimisation and budget comparison move into a new pure module `backend/app/tours/ledger_engine.py` with no database, web or network import, like `app/planner/engine.py` (Cost-Planner test PLN-E01-07). A TypeScript port `frontend/src/utils/ledgerEngine.ts` gives the same answers offline. Both run the same JSON test vectors (`backend/tests/ledger_examples.json`), so they cannot drift.
3. **The server is the source of truth.** The client's offline numbers are labelled provisional until synced.
4. **The planner is read, never re-run.** The ledger copies a Trip Brief's stored `estimate` snapshot (section 16).

### 10.2 High-level architecture

Solid boxes exist today; boxes marked NEW are proposed.

```mermaid
flowchart LR
    subgraph Client["PWA on phone or desktop (existing: React 18, Vite, Workbox)"]
        BT["Budget routes and components (NEW)"]
        LE["ledgerEngine.ts (NEW)"]
        LS["ledgerStore.ts: cache and outbox (NEW)"]
        IDB[("IndexedDB abhijatri-offline (existing, v4 NEW stores)")]
        API_C["api/tours.ts (existing, extended)"]
        BT --> LE
        BT --> LS
        LS --> IDB
        BT --> API_C
        LS --> API_C
    end
    subgraph Server["FastAPI /api/v1 (existing)"]
        R["tours/routes.py (existing, extended)"]
        WS["tours/workspace.py budget service (existing, refactored)"]
        ENG["tours/ledger_engine.py (NEW, pure)"]
        POL["tours/policy.py (existing, new actions)"]
        IDEM["idempotency.py (existing)"]
        PB["planner/briefs.py (existing, read-only use)"]
        NOTI["notify outbox (existing, new templates)"]
        AUD["audit_events (existing)"]
        R --> WS
        WS --> ENG
        WS --> POL
        R --> IDEM
        WS --> PB
        WS --> NOTI
        WS --> AUD
    end
    DB[("Supabase Postgres: tours, ledger tables, trip_briefs")]
    API_C -->|"HTTPS, cookie session, CSRF, Idempotency-Key"| R
    WS --> DB
    PB --> DB
```

### 10.3 Frontend component architecture

| Unit | Responsibility | Status |
|---|---|---|
| `pages/tours/BudgetRoutes.tsx` | Nested routes of section 8.2 (lazy chunk) | NEW (replaces `BudgetTab` in `ToursPage.tsx`) |
| `components/tours/budget/BudgetDashboard.tsx` | Screen 1 | NEW |
| `components/tours/budget/ExpenseForm.tsx` | Screen 5 | NEW |
| `components/tours/budget/SplitEditor.tsx` | Screen 6 | NEW |
| `components/tours/budget/BalanceList.tsx`, `TransferList.tsx`, `TransferWhySheet.tsx` | Screens 7, 8 | NEW |
| `components/tours/budget/SettlementForm.tsx` | Screen 9 | NEW |
| `components/tours/budget/ExpenseDetail.tsx` | Screen 10 | NEW |
| `components/tours/budget/PlanComparison.tsx` | Screen 11 | NEW |
| `components/tours/budget/SyncChip.tsx`, `SyncScreen.tsx` | Screen 12 | NEW |
| `utils/money.ts` | Parse decimal text (Bangla or Latin digits) to integer paisa; format paisa with `formatNumber` | NEW |
| `utils/ledgerEngine.ts` | Allocation, net, transfers, explanation (port of the Python engine) | NEW |
| `offline/ledgerStore.ts` | Ledger cache, outbox, flush, conflict state | NEW |
| `hooks/useLedger.ts` | Loads cache then network, exposes state and actions | NEW (follows `useApiResource` pattern) |
| `api/tours.ts` | New typed calls; **stable** idempotency keys passed in by the caller (fixes B2) | Existing, extended |
| `components/common/StatusViews.tsx`, `components/ui/*` | Loading, error, empty; primitives | Existing |

State: local component state plus the `useLedger` hook; no new state library (the VUI Architecture mentions TanStack Query, but `package.json` does not include it and this feature does not need it). [V]

### 10.4 Backend service architecture

| Unit | Responsibility | Status |
|---|---|---|
| `tours/routes.py` | HTTP layer, auth, CSRF, idempotency wrapper `_idempotent` | Existing, new routes |
| `tours/workspace.py` (budget part) → `tours/ledger.py` | Transactions, locking, validation, persistence, events | Existing code moved to its own file |
| `tours/ledger_engine.py` | Pure calculations | NEW |
| `tours/ledger_schemas.py` | Pydantic request and response models (unknown fields refused, like the planner) | NEW (today the routes take `dict[str, Any]`) |
| `tours/policy.py` | `can(role, action)` table gains ledger actions | Existing |
| `tours/service.py` | On confirmation create the ledger; on join, leave, removal update participants | Existing, hooks added |
| `planner/briefs.py` | `owned()` to read a brief the organiser owns | Existing, read only |
| `notify/registry.py` | Templates `ledger.*` | Existing, entries added |
| `jobs` | Nightly invariant check (section 13.10); no other scheduled job | Existing runner |

### 10.5 Component interaction: add an expense (online)

```mermaid
sequenceDiagram
    participant C as Client
    participant R as routes.py
    participant I as idempotency
    participant L as ledger.py
    participant E as ledger_engine
    participant DB as Postgres
    participant N as notify outbox
    C->>R: POST /tours/{id}/expenses (Idempotency-Key, client_id)
    R->>I: claim(scope, TOUR_EXPENSE, key)
    alt replay
        I-->>R: stored 201 body
        R-->>C: 201 Idempotent-Replayed true
    else first time
        R->>L: add_expense(viewer, tour, body)
        L->>DB: SELECT ledger FOR UPDATE
        L->>DB: check client_id unique in ledger
        L->>E: allocate(amount, method, entries, rotation)
        E-->>L: shares, extra paisa owner
        L->>DB: INSERT expense, payers, shares, history, event
        L->>DB: UPDATE ledger seq and version
        L->>N: enqueue ledger.expense_added (digest)
        L-->>R: expense and ledger summary
        R->>I: store response
        R-->>C: 201
    end
```

### 10.6 Data flow: expense creation to settlement

```mermaid
flowchart TD
    A["Expense input: amount text, payers, split"] --> B["Parse decimal text to paisa (no float)"]
    B --> C["Allocate shares (largest remainder, rotating tie-break)"]
    C --> D["Persist expense, payers, shares; deferred triggers check sums"]
    D --> E["Ledger event and history row"]
    E --> F["Net per participant = paid - share + sent - received (confirmed)"]
    F --> G["Minimise transfers (exact up to 16, else greedy)"]
    G --> H["Suggested transfers with explanations (not stored)"]
    H --> I["Member pays outside Abhijatri (bKash, Nagad, cash)"]
    I --> J["Record settlement: pending or confirmed"]
    J --> F
```

### 10.7 Authentication and authorisation

- **Authentication:** unchanged. Member session cookies, `X-CSRF-Token` on writes, the API proxies Supabase Auth (API 1.1, 1.2). Verified Member and adult gates apply as for all tour routes (`_viewer(..., "tours_budget")`).
- **Authorisation:** every ledger call resolves the viewer's **participant** in that tour's ledger (active or former) and checks `policy.can(role, action)`. A ledger of another tour answers `404 NOT_FOUND`, never `403` (as Trip Briefs and tours do).
- **Feature flag:** existing `tours_budget` (VUI Architecture 16).

### 10.8 Currency conversion service

Phases 1 to 4: none (BDT only). Phase 5: a small function `ledger_engine.convert(original_minor, exponent, rate) -> paisa` (Decimal, half up), with rates entered by the user. An optional **reference rate** endpoint can be added only after the owner picks a source (section 19.4, U-6); it would be cached daily in Postgres (`currency_reference_rates`) and shown as a suggestion with its date. Nothing re-converts stored expenses.

### 10.9 Notifications

Reuse the outbox and template registry. New templates, Bangla and English, in-app by default, email off (members can change it in existing preferences):

| Event | To | When | Batching |
|---|---|---|---|
| `ledger.expense_added` | Participants in the split, not the author | New expense | Digest: at most one notification per ledger per 30 minutes ("3 new expenses in Cox's Bazar trip") |
| `ledger.expense_changed` | Affected participants | Edit or delete that changes their share or payment | Digest as above |
| `ledger.settlement_to_confirm` | Receiver | Payer-recorded settlement | Immediate |
| `ledger.settlement_answered` | Payer | Receiver confirmed or rejected | Immediate |
| `ledger.expense_flagged` | Organisers, author | Flag raised | Immediate |
| `ledger.reminder_unsettled` | Debtors | 3 and 14 days after the tour ends while net < 0 | Once each |

### 10.10 Logging, auditing and error handling

- **Ledger events:** append-only `ledger_events` (section 11) for every state change: expense created, edited, deleted, restored, flagged, resolved; settlement recorded, confirmed, rejected, voided; participant joined, left, inclusion changed; plan linked; ledger closed, reopened. Each row has actor, time, `ledger_seq`, and a compact payload. `expense_history` keeps full before and after snapshots.
- **Staff access:** routine staff access is impossible; break-glass (VUI 16.3) reads are written to `audit_events` with the reason.
- **Logs:** request id, route, status, latency, ledger id. Never amounts with names, descriptions, notes or settlement methods in logs (Security logging rules).
- **Errors:** the standard bilingual error body (API 2). New codes in section 12.7.
- **Invariant failures** (balances not summing to zero, shares not adding up) are `500 INTERNAL_ERROR` to the client and an alert to operations; they must never be possible because of the database constraints, so an alert means a bug.

---

## 11. Database and ER Design

### 11.1 Approach

Postgres (Supabase), Alembic migration `0026_ledger` (next after `0025_planner_catalogue`). All tables: UUID primary keys `gen_random_uuid()`, `created_at`, `updated_at`, **RLS enabled with no `anon` or `authenticated` grants** (the API connects with its service role and enforces `can()`; VUI Architecture 5). Enumerations are text columns with CHECK constraints, as in the existing tours tables.

The migration **keeps the existing table names** (`expenses`, `expense_shares`, `expense_history`, `settlements`) and adds a ledger and participants, so existing data and code paths survive.

### 11.2 Entities

#### `expense_ledgers` (NEW) — conceptual "TripExpenseGroup"

| Column | Type | Rule |
|---|---|---|
| `id` | uuid PK | |
| `tour_id` | uuid FK `tours.id` ON DELETE RESTRICT, NULL | Unique where not null |
| `trip_brief_id` | uuid FK `trip_briefs.id` ON DELETE SET NULL, NULL | Only for private ledgers (7.8; not used before the owner decides) |
| `currency` | char(3) | `'BDT'`; CHECK `currency = 'BDT'` until Phase 5 |
| `state` | text | `OPEN`, `CLOSED`, `ARCHIVED` |
| `seq` | bigint | Incremented on every change; drives sync |
| `version` | int | Optimistic lock for ledger settings |
| `plan_source` | text NULL | `TOUR_RANGE`, `TRIP_BRIEF` |
| `plan_snapshot` | jsonb NULL | Copy of the brief's `estimate` (section 16) |
| `plan_brief_id` | uuid NULL | The brief copied (no FK: the brief may be deleted later; the snapshot stays) |
| `plan_rules_version`, `plan_catalogue_version` | text NULL | From the brief |
| `plan_linked_by`, `plan_linked_at` | uuid, timestamptz NULL | |
| `closed_at`, `closed_by` | NULL | |

Constraints: CHECK exactly one of `tour_id`, `trip_brief_id` is not null (`num_nonnulls(tour_id, trip_brief_id) = 1`). Index: unique `(tour_id)`.

#### `ledger_participants` (NEW) — "ExpenseParticipant"

| Column | Type | Rule |
|---|---|---|
| `id` | uuid PK | |
| `ledger_id` | uuid FK ON DELETE CASCADE | |
| `user_id` | uuid FK `users.id` ON DELETE SET NULL, NULL | Null for companions and deleted accounts |
| `tour_member_id` | uuid FK `tour_members.id` ON DELETE SET NULL, NULL | Link for sync with membership |
| `companion_id` | uuid NULL | `tour_companions` row for a companion |
| `responsible_participant_id` | uuid FK self NULL | Guardian for companions; required when `kind = COMPANION` |
| `kind` | text | `MEMBER`, `COMPANION` |
| `label` | text | Display label snapshot (first name); replaced by "Former tourmate" on account deletion |
| `position` | int | Join order in the ledger; used by the tie-break |
| `default_weight` | int | 1 to 99, default 1 |
| `include_in_new` | bool | Default true; false after leaving |
| `joined_at`, `left_at` | timestamptz | `left_at` null while active |

Constraints: unique `(ledger_id, user_id)` where `user_id` not null; unique `(ledger_id, position)`; CHECK `kind = 'COMPANION'` ⇔ `responsible_participant_id IS NOT NULL`. Indexes: `(ledger_id)`, `(user_id)`.

#### `expenses` (EXISTING, extended) — "Expense"

| Column | Change | Rule |
|---|---|---|
| `ledger_id` | ADD uuid FK NOT NULL (backfilled) | |
| `tour_id` | keep (denormalised for existing queries) | |
| `client_id` | ADD uuid NULL | Unique `(ledger_id, client_id)`: permanent duplicate guard for offline replays |
| `amount_paisa` | keep bigint > 0 | BDT amount used in all maths; ≤ 100,000,000 (৳10,00,000) |
| `category` | widen CHECK | 8 planner categories + 5 legacy values |
| `incurred_on` | ADD date NOT NULL (backfill `created_at` Dhaka date) | |
| `split_method` | ADD text NOT NULL default `EQUAL` (legacy rows `EXACT` when shares differ by more than 1 paisa) | `EQUAL`, `EXACT`, `PERCENT`, `SHARES` |
| `rotation` | ADD int NOT NULL | Tie-break offset = ledger `seq` at creation |
| `note` | ADD text NULL ≤ 500 | |
| `original_amount_minor`, `original_currency`, `original_exponent`, `fx_rate`, `fx_source`, `fx_at` | ADD NULL (Phase 5) | `fx_rate NUMERIC(20,10) > 0`; all null or all set (CHECK) |
| `receipt_object` | ADD text NULL (Phase 5) | Storage key under `processed/` |
| `flag_state` | ADD text NULL | `OPEN`, `RESOLVED` |
| `paid_by` | keep as **primary payer** for compatibility; source of truth becomes `expense_payers` | |
| `settled` | **deprecate** (B4): stop reading; drop in a later migration | |
| `author_id` | change FK to ON DELETE SET NULL, nullable | Account deletion keeps the expense |
| `deleted_at`, `deleted_by` | keep / ADD | Soft delete |
| `version` | keep | Optimistic lock |

Indexes: `(ledger_id, deleted_at, incurred_on)`, `(ledger_id, client_id)` unique partial where `client_id` not null.

#### `expense_payers` (NEW)

| Column | Type | Rule |
|---|---|---|
| `expense_id` | uuid FK ON DELETE CASCADE | PK part |
| `participant_id` | uuid FK `ledger_participants.id` ON DELETE RESTRICT | PK part |
| `amount_paisa` | bigint > 0 | |

Deferred constraint trigger: sum equals `expenses.amount_paisa` (same pattern as `expense_shares_add_up`).

#### `expense_shares` (EXISTING, changed) — "ExpenseSplit"

| Column | Change | Rule |
|---|---|---|
| `participant_id` | ADD uuid FK `ledger_participants.id` ON DELETE RESTRICT; becomes PK with `expense_id` | |
| `user_id` | keep nullable for one release, then drop (B6) | |
| `share_paisa` | keep ≥ 0 | |
| `input_value` | ADD numeric(9,2) NULL | Percent (e.g. 33.33) or weight (integer) or exact BDT, per method |

Existing deferred trigger "shares add up" stays.

#### `expense_history` (EXISTING, kept)

Before and after snapshots per change. Snapshot shape gains `payers`, `split_method`, `inputs`, `incurred_on`, `version`.

#### `settlements` (EXISTING, extended) — "Settlement"

| Column | Change | Rule |
|---|---|---|
| `ledger_id` | ADD FK NOT NULL (backfill) | |
| `from_participant_id`, `to_participant_id` | ADD FK participants NOT NULL (backfill from users) | CHECK different |
| `from_user`, `to_user` | keep for one release, then drop | |
| `amount_paisa` | keep > 0 | |
| `state` | ADD text | `PENDING`, `CONFIRMED`, `REJECTED`, `VOIDED`; existing rows `CONFIRMED` |
| `recorded_by` (rename of `marked_by`), `answered_by`, `answered_at` | | |
| `method_label` | ADD text NULL | `BKASH`, `NAGAD`, `ROCKET`, `CASH`, `BANK`, `OTHER` (labels only) |
| `note` | ADD text NULL ≤ 140 | Client and server warn on 11+ consecutive digits (account-number guard) |
| `paid_on` | ADD date | |
| `client_id` | ADD uuid NULL | Unique `(ledger_id, client_id)` |

Index: `(ledger_id, state)`.

#### `ledger_events` (NEW) — "ExpenseAuditLog"

| Column | Type | Rule |
|---|---|---|
| `id` | bigint identity PK | |
| `ledger_id` | uuid FK ON DELETE CASCADE | |
| `seq` | bigint | Unique `(ledger_id, seq)` |
| `kind` | text | e.g. `expense.created`, `settlement.confirmed` |
| `actor_participant_id` | uuid NULL | |
| `subject_id` | uuid NULL | Expense, settlement or participant id |
| `payload` | jsonb | Minimal: ids, amounts, versions; no free text |
| `created_at` | timestamptz | |

Append-only: `REVOKE UPDATE, DELETE` from the API role; a trigger raises on update or delete (same approach as `audit_events`).

#### Sync metadata

No separate table. Sync uses `expense_ledgers.seq`, `ledger_events.seq`, `expenses.version`, the `client_id` columns, and the existing `request_idempotency` table. The device keeps its own outbox (section 15). This avoids a server-side per-device table and its privacy cost.

#### `currency_reference_rates` (Phase 5, only if U-6 is decided)

`(currency char(3), on_date date, bdt_per_unit numeric(20,10), source text, fetched_at)`, PK `(currency, on_date, source)`.

#### `ExpenseCategory`

Not a table: the fixed planner category list (Cost-Planner 4) with bilingual labels from `planner/texts.py`, exposed by `GET /planner/rules` (`categories`). [V] One list for planner and splitter.

### 11.3 Monetary precision

- Integer minor units (`BIGINT` paisa) in every ledger table. Postgres `bigint` holds up to 9.2 × 10^18 paisa; the per-expense cap (৳10,00,000 = 10^8 paisa) and a ledger cap of 5,000 expenses keep every sum far below it.
- Python: `int` only in the engine; `Decimal` only to parse input text and for Phase 5 rates. TypeScript: amounts as `number` integers in paisa, all below `Number.MAX_SAFE_INTEGER` (9 × 10^15) under the caps; percentages as integer basis points.
- Input parsing (fixes B1): accept `"1200"`, `"1200.5"`, `"1,200.50"`, Bangla digits `"১২০০.৫০"`; reject more than 2 decimals (`VALIDATION_FAILED`, code `TOO_PRECISE`), negatives, exponents, `NaN`.
- API (fixes B15, additive): every money field gains a sibling `{ "amount": "1200.50", "currency": "BDT" }` while `*_paisa` integers stay for existing clients. [Rec AM-4]

### 11.4 Historical integrity, soft delete and membership history

- Expenses are **soft-deleted** (`deleted_at`, `deleted_by`) and can be restored; deletion is a ledger event. Hard deletion happens only with the whole tour at the end of the retention period (Security retention schedule; [A] 2 years after the tour ends unless the owner sets another value).
- Shares and payers reference **participants**, never users directly, with `ON DELETE RESTRICT`: an account deletion sets `ledger_participants.user_id = NULL` and replaces `label`; no money row changes (fixes B6).
- Participants are never deleted while any share, payer or settlement references them.

### 11.5 Idempotency

Two layers, as for reviews (API 3): the 72-hour `Idempotency-Key` replay (`request_idempotency`) for every write, and a **permanent** `client_id` unique constraint for creates (expenses and settlements). New endpoint names in `idempotency.Endpoint`: `TOUR_EXPENSE` (exists), `TOUR_EXPENSE_EDIT`, `TOUR_SETTLEMENT`, `TOUR_SETTLEMENT_ANSWER`, `TOUR_LEDGER_PLAN`. Never rename them (comment in `idempotency.py`).

### 11.6 Transactions and concurrency

- Every ledger write runs in one transaction that first takes `SELECT … FROM expense_ledgers WHERE id = :id FOR UPDATE`. This serialises writes per ledger (at most 30 people, so contention is negligible) and gives a total order for `seq`.
- Lock order: tour row (only for membership changes, which already lock it, VUI Architecture 6.1), then ledger row, then expense rows. Ledger writes never lock the tour row, so no deadlock with membership changes. Membership hooks lock tour then ledger, the same order.
- Edits require `expected_version` (mandatory, unlike today); a mismatch returns `409 STALE_VERSION` with the current expense.
- Deferred triggers check payers and shares sums at commit.

### 11.7 ER diagram

```mermaid
erDiagram
    TOURS ||--o| EXPENSE_LEDGERS : "has one"
    TRIP_BRIEFS |o--o{ EXPENSE_LEDGERS : "private ledger anchor (decision 7.8)"
    EXPENSE_LEDGERS ||--o{ LEDGER_PARTICIPANTS : "has"
    USERS |o--o{ LEDGER_PARTICIPANTS : "is"
    TOUR_MEMBERS |o--o| LEDGER_PARTICIPANTS : "mirrors"
    LEDGER_PARTICIPANTS |o--o{ LEDGER_PARTICIPANTS : "guardian of"
    EXPENSE_LEDGERS ||--o{ EXPENSES : "contains"
    EXPENSES ||--|{ EXPENSE_PAYERS : "paid by"
    EXPENSES ||--|{ EXPENSE_SHARES : "split into"
    EXPENSES ||--o{ EXPENSE_HISTORY : "changes"
    LEDGER_PARTICIPANTS ||--o{ EXPENSE_PAYERS : "pays"
    LEDGER_PARTICIPANTS ||--o{ EXPENSE_SHARES : "owes"
    EXPENSE_LEDGERS ||--o{ SETTLEMENTS : "records"
    LEDGER_PARTICIPANTS ||--o{ SETTLEMENTS : "sends or receives"
    EXPENSE_LEDGERS ||--o{ LEDGER_EVENTS : "logs"

    EXPENSE_LEDGERS {
        uuid id PK
        uuid tour_id FK
        uuid trip_brief_id FK
        char currency
        text state
        bigint seq
        int version
        text plan_source
        jsonb plan_snapshot
    }
    LEDGER_PARTICIPANTS {
        uuid id PK
        uuid ledger_id FK
        uuid user_id FK
        uuid tour_member_id FK
        uuid responsible_participant_id FK
        text kind
        text label
        int position
        int default_weight
        bool include_in_new
        timestamptz left_at
    }
    EXPENSES {
        uuid id PK
        uuid ledger_id FK
        uuid client_id
        bigint amount_paisa
        text category
        date incurred_on
        text split_method
        int rotation
        int version
        timestamptz deleted_at
    }
    EXPENSE_PAYERS {
        uuid expense_id PK
        uuid participant_id PK
        bigint amount_paisa
    }
    EXPENSE_SHARES {
        uuid expense_id PK
        uuid participant_id PK
        bigint share_paisa
        numeric input_value
    }
    EXPENSE_HISTORY {
        uuid id PK
        uuid expense_id FK
        uuid actor_id FK
        jsonb before
        jsonb after
    }
    SETTLEMENTS {
        uuid id PK
        uuid ledger_id FK
        uuid from_participant_id FK
        uuid to_participant_id FK
        bigint amount_paisa
        text state
        text method_label
        uuid client_id
    }
    LEDGER_EVENTS {
        bigint id PK
        uuid ledger_id FK
        bigint seq
        text kind
        jsonb payload
    }
```

### 11.8 Migration and backfill (`0026_ledger`)

1. Create `expense_ledgers`; insert one per confirmed tour (`state` from tour lifecycle; `seq` 0).
2. Create `ledger_participants` from `tour_members` (all states; `left_at` from membership end; `position` by `joined_at`, then id).
3. Add columns to `expenses`, `expense_shares`, `settlements`; backfill `ledger_id`, `participant_id`, `from/to_participant_id`, `incurred_on`, `split_method`, `rotation = 0`, settlement `state = CONFIRMED`.
4. Create `expense_payers` from `expenses.paid_by` (one row, full amount).
5. Create `ledger_events` with one `ledger.migrated` event per ledger.
6. Add constraints and triggers after backfill; validate.
7. Code reads the new columns from the same release; legacy columns are dropped in a later migration after one release.

Downgrade drops only new objects; the legacy columns are untouched until the drop migration.

---

## 12. API Specifications

### 12.1 Conventions (inherited)

Base `/api/v1`; JSON UTF-8; UUIDs; UTC timestamps; dates in Asia/Dhaka; the bilingual error body of API 2; `Cache-Control: no-store` on every ledger route; member session cookie and `X-CSRF-Token` on writes; `Idempotency-Key` (UUID) on every write, **stable across retries of the same user action** (fixes B2); unknown request fields refused with `422 VALIDATION_FAILED` / `UNKNOWN_FIELD` (as in API 5.24.2). All ledger routes need a Verified Member who is (or was, for read and settlement) a participant of that tour; anything else is `404 NOT_FOUND`. The tours API uses `{public_id}` in paths; this is kept.

**No endpoint duplicates the planner:** the splitter never estimates. Planner routes (`/planner/*`, `/trip-briefs/*`) are unchanged.

### 12.2 Endpoint list

| Method and path | Purpose | Status |
|---|---|---|
| `GET /tours/{public_id}/budget` | Ledger summary: participants, totals, balances, transfers, recent expenses, plan summary, `seq` | Existing, response extended |
| `GET /tours/{public_id}/expenses?after=&limit=&category=&payer=&include_deleted=` | Paged expense list | NEW |
| `POST /tours/{public_id}/expenses` | Create expense | Existing, body extended |
| `GET /tours/{public_id}/expenses/{expense_id}` | Details with payers, shares, history | NEW |
| `PATCH /tours/{public_id}/expenses/{expense_id}` | Edit, delete (`{"delete": true}`), restore (`{"restore": true}`) | Existing, `expected_version` now required |
| `POST /tours/{public_id}/expenses/{expense_id}/flag` | Flag or resolve a flag | NEW |
| `GET /tours/{public_id}/participants/{participant_id}/balance` | Breakdown and explanation for one person | NEW |
| `PATCH /tours/{public_id}/participants/{participant_id}` | Organisers: `include_in_new`, `default_weight`; add a companion via `POST /tours/{public_id}/participants` | NEW |
| `POST /tours/{public_id}/settlements` | Record "I paid" or "I received" | Existing, body extended |
| `POST /tours/{public_id}/settlements/{settlement_id}/answer` | Receiver confirms or rejects; recorder voids | NEW |
| `GET /tours/{public_id}/budget/comparison` | Planned versus actual | NEW |
| `PUT /tours/{public_id}/budget/plan` | Link a Trip Brief snapshot or fall back to the tour range | NEW |
| `GET /tours/{public_id}/ledger/changes?after_seq=` | Sync: everything changed after a sequence number | NEW |
| `POST /tours/{public_id}/ledger/close`, `POST /tours/{public_id}/ledger/reopen` | Close or reopen | NEW |

Methods stay within the CORS list (`GET`, `POST`, `PUT`, `PATCH`; API 1.2), which is why delete and restore are `PATCH` actions as today.

### 12.3 `POST /tours/{public_id}/expenses`

Auth: participant with `expense.add`, ledger `OPEN`, tour `CONFIRMED`, `ONGOING` or `COMPLETED` and not suspended (existing rule). Headers: `Idempotency-Key`, `X-CSRF-Token`.

Request:

```json
{
  "client_id": "6b0b2c7e-3d0e-4b8e-9a51-1d7c6f1f2a90",
  "description": "ঢাকা থেকে কক্সবাজার বাস",
  "amount": "3600.00",
  "currency": "BDT",
  "category": "intercity_transport",
  "incurred_on": "2027-01-14",
  "payers": [{ "participant_id": "p-anika", "amount": "3600.00" }],
  "split": {
    "method": "EQUAL",
    "entries": [
      { "participant_id": "p-anika" }, { "participant_id": "p-babu" },
      { "participant_id": "p-chandni" }, { "participant_id": "p-dipu" }
    ]
  },
  "note": null
}
```

`split.entries[].value` is required for `EXACT` (decimal BDT string), `PERCENT` (decimal string, 2 places, sum `"100.00"`) and `SHARES` (integer 0 to 99). `payers` defaults to the author with the full amount. Legacy bodies (`amount_bdt`, `amount_paisa`, `paid_by`, `shared_by`, `shares`) keep working for one release and are mapped to the new shape.

Response `201`:

```json
{
  "expense": {
    "id": "e-91c…", "client_id": "6b0b2c7e-…", "version": 1,
    "description": "ঢাকা থেকে কক্সবাজার বাস", "category": "intercity_transport",
    "category_label": { "bn": "আন্তঃজেলা যাতায়াত", "en": "Intercity transport" },
    "amount": { "amount": "3600.00", "currency": "BDT" }, "amount_paisa": 360000,
    "incurred_on": "2027-01-14",
    "payers": [{ "participant_id": "p-anika", "name": "Anika", "amount_paisa": 360000 }],
    "split": { "method": "EQUAL", "extra_paisa_to": [],
      "shares": [
        { "participant_id": "p-anika", "name": "Anika", "share_paisa": 90000 },
        { "participant_id": "p-babu", "name": "Babu", "share_paisa": 90000 },
        { "participant_id": "p-chandni", "name": "Chandni", "share_paisa": 90000 },
        { "participant_id": "p-dipu", "name": "Dipu", "share_paisa": 90000 }
      ] },
    "author_is_you": true, "created_at": "2027-01-14T03:12:09Z"
  },
  "ledger": { "seq": 42, "my_net_paisa": 270000, "total_paisa": 360000 }
}
```

The full budget view is no longer returned by every write (today's handlers return `budget(...)`), which keeps responses small on 3G; the client patches its cache and calls `GET /budget` or `/ledger/changes` when needed.

Errors:

| HTTP | `code` | `field_errors` examples |
|---|---|---|
| 422 | `VALIDATION_FAILED` | `amount` `TOO_PRECISE` / `OUT_OF_RANGE` / `REQUIRED`; `payers` `MUST_ADD_UP`; `split.entries` `MUST_ADD_UP` / `EMPTY`; `split.entries[2].participant_id` `PARTICIPANT_INACTIVE`; `incurred_on` `OUT_OF_RANGE`; `category` `INVALID_VALUE`; `UNKNOWN_FIELD` |
| 409 | `DUPLICATE_CLIENT_ID` | Same `client_id`, different body (same body returns the stored expense with `200` and `duplicate_recovered: true`, like `POST /reviews/guest`) |
| 409 | `IDEMPOTENCY_KEY_REUSED`, `IDEMPOTENCY_REQUEST_IN_PROGRESS` | API 3 |
| 409 | `LEDGER_CLOSED` | |
| 409 | `MODULE_LOCKED` | Before confirmation (replaces `CHAT_LOCKED`, B11) |
| 422 | `TRANSITION_NOT_ALLOWED` | Tour suspended or cancelled |
| 404 | `NOT_FOUND` | Not a participant, or no such tour |
| 429 | `RATE_LIMITED` | Section 14.6 |

### 12.4 `PATCH /tours/{public_id}/expenses/{expense_id}`

Auth: author or organiser (`expense.edit_own`, `expense.edit_any`). Body: any create field plus required `expected_version`; or `{ "expected_version": 3, "delete": true }`; or `{ "expected_version": 4, "restore": true }`.

Response `200`: `{ "expense": {...}, "ledger": {...}, "changed_balances": [{ "participant_id": "p-babu", "before_paisa": 75000, "after_paisa": 95000 }] }`.

Errors: `409 STALE_VERSION` with `current` (the latest expense) in the body; `403 FORBIDDEN` (not author or organiser); `409 LEDGER_CLOSED`; validation as 12.3.

### 12.5 `POST /tours/{public_id}/settlements` and `/answer`

Request:

```json
{
  "client_id": "c1f3…", "direction": "PAID",
  "counterparty_id": "p-anika", "amount": "1350.00",
  "method_label": "BKASH", "paid_on": "2027-01-17", "note": null,
  "acknowledge_overpay": false
}
```

`direction: "PAID"` means the viewer paid the counterparty (state `PENDING`); `"RECEIVED"` means the viewer received from the counterparty (state `CONFIRMED`). An organiser may record for two others with `from_participant_id` and `to_participant_id`; that settlement is `PENDING` until the receiver answers.

Response `201`: `{ "settlement": { "id": "s-…", "state": "PENDING", "from": {...}, "to": {...}, "amount_paisa": 135000, "method_label": "BKASH" }, "ledger": { "seq": 57, "my_net_paisa": -135000 } }`.

Errors: `422 VALIDATION_FAILED` (`counterparty_id` `SELF`, `amount` `TOO_PRECISE`, `note` `LOOKS_LIKE_ACCOUNT_NUMBER`); `409 OVERPAY_NOT_ACKNOWLEDGED` with `{ "owed_paisa": 115000 }` when the amount exceeds the current pair debt and `acknowledge_overpay` is false; `409 LEDGER_CLOSED`.

`POST …/settlements/{id}/answer` `{ "answer": "CONFIRM" | "REJECT" | "VOID", "reason": "…" }`. `CONFIRM`/`REJECT` only by the receiver, only from `PENDING`. `VOID` by the recorder (or an organiser) from `PENDING` or `CONFIRMED`; a voided confirmed settlement is a ledger event and notifies both sides. Wrong state: `409 INVALID_TRANSITION`.

### 12.6 `GET /tours/{public_id}/budget`

Response `200` (abridged):

```json
{
  "ledger": { "id": "l-…", "state": "OPEN", "seq": 57, "currency": "BDT" },
  "you": { "participant_id": "p-dipu", "role": "TOURMATE", "net_paisa": -135000 },
  "participants": [
    { "id": "p-anika", "name": "Anika", "kind": "MEMBER", "active": true, "paid_paisa": 480000, "share_paisa": 285000, "sent_paisa": 0, "received_paisa": 0, "net_paisa": 195000 }
  ],
  "transfers": [
    { "from": "p-dipu", "to": "p-anika", "amount_paisa": 135000, "amount": { "amount": "1350.00", "currency": "BDT" } }
  ],
  "transfers_optimal": true,
  "pending_settlements": [],
  "totals": { "spent_paisa": 1090000, "expense_count": 4, "flagged": 0 },
  "plan": { "source": "TRIP_BRIEF", "expected_total": "36560", "low_total": "27758", "high_total": "48540" },
  "recent_expenses": [ "… 20 newest …" ],
  "notice": { "bn": "অভিযাত্রী কখনো টাকা লেনদেন, জমা বা চায় না। …", "en": "Abhijatri never moves, holds or asks for money. …" }
}
```

### 12.7 Budget comparison and plan

`PUT /tours/{public_id}/budget/plan` (organisers) `{ "source": "TRIP_BRIEF", "brief_id": "…", "expected_version": 2 }` or `{ "source": "TOUR_RANGE" }`. The server loads the brief with `planner.briefs.owned(session, viewer.user_id, brief_id)`: **only the brief's owner can link it**, and another member's brief is `404`, as in API 5.24.3. The brief's `estimate` JSON, `rules_version` and `catalogue_version` are copied; contacts and notes are **never** copied.

`GET /tours/{public_id}/budget/comparison` returns:

```json
{
  "plan": { "source": "TRIP_BRIEF", "rules_version": "planner-rules-1.0.0", "catalogue_version": "…", "as_of": "2026-11-10",
            "party": 4, "days": 3, "confidence": { "label": "Medium", "score": "0.7898" } },
  "participants_now": 4,
  "warnings": [{ "code": "party_differs", "text": { "bn": "…", "en": "The estimate was for 4 people; this tour has 6." } }],
  "rows": [
    { "group": "transport", "label": { "bn": "যাতায়াত", "en": "Transport" },
      "planned": { "low": "10970", "expected": "13560", "high": "17280" }, "actual": "15000.00",
      "difference_expected": "1440.00", "status": "within_range" }
  ],
  "total": { "planned": { "low": "27758", "expected": "36560", "high": "48540" }, "actual": "38900.00", "remaining_expected": "-2340.00" },
  "per_person": { "planned_expected": "9140", "actual_average": "9725.00", "you": "9600.00" }
}
```

Planned values are the planner's **exact** decimal strings from the snapshot; the screen displays them with the planner's own display rule (nearest ৳10, halves up; Cost-Planner 8). Actual values are exact to the paisa. Errors: `404 NOT_FOUND` (brief not yours), `409 STALE_VERSION`, `422 VALIDATION_FAILED` (`brief_id` `DESTINATION_NOT_IN_TOUR` when the brief's destination is not one of the tour's destinations).

### 12.8 `GET /tours/{public_id}/ledger/changes?after_seq=57`

Returns `{ "seq": 63, "expenses": [ changed or deleted expenses, full ], "settlements": [ changed ], "participants": [ changed ], "full_resync": false }`. When `after_seq` is older than 30 days of events or the ledger was migrated, `full_resync: true` tells the client to reload `GET /budget` and the expense pages. Former participants may call it.

### 12.9 New error codes (to add to `errors.py` and API 2)

| HTTP | Code | When |
|---|---|---|
| 409 | `MODULE_LOCKED` | Budget before confirmation |
| 409 | `LEDGER_CLOSED` | Write to a closed ledger |
| 409 | `DUPLICATE_CLIENT_ID` | Client id reused with a different body |
| 409 | `OVERPAY_NOT_ACKNOWLEDGED` | Settlement above the pair debt without acknowledgement |
| Field codes | `TOO_PRECISE`, `MUST_ADD_UP` (exists), `PARTICIPANT_INACTIVE`, `SELF`, `LOOKS_LIKE_ACCOUNT_NUMBER`, `DESTINATION_NOT_IN_TOUR` | |

Existing codes reused: `STALE_VERSION`, `INVALID_TRANSITION`, `TRANSITION_NOT_ALLOWED`, `FORBIDDEN`, `NOT_FOUND`, `RATE_LIMITED`, `IDEMPOTENCY_*`.

---

## 13. Business Logic and Algorithms

All amounts are integers in paisa. All functions below live in `ledger_engine.py` and `ledgerEngine.ts` and are pure.

### 13.1 One allocation routine for every split method

Every method reduces to **allocating an integer amount `A` in proportion to integer weights `w_i`** with the largest remainder method:

| Method | Weights `w_i` |
|---|---|
| `EQUAL` | 1 for each included participant |
| `SHARES` | The integer share (0 to 99) |
| `PERCENT` | Percent in basis points (33.33% → 3333); must sum to 10,000 |
| `EXACT` | Not allocated: the entered paisa are the shares; must sum to `A` |

```text
function allocate(A, entries, rotation):
    # entries: list of (participant_id, position, weight), weight >= 0, sum(weight) > 0
    W = sum(weight for each entry)
    n = number of entries
    for each entry e:
        e.share     = floor(A * e.weight / W)        # integer division
        e.remainder = (A * e.weight) mod W
    left = A - sum(e.share)                           # 0 <= left < n
    order entries by (remainder descending, (position - rotation) mod n ascending)
    give 1 paisa to each of the first `left` entries
    return shares, list of entries that received the extra paisa
```

- Exact: shares always add up to `A`; nobody is off by more than 1 paisa from their exact proportional value.
- **Tie-break that rotates:** `rotation` is the ledger `seq` when the expense was created, so for equal remainders the extra paisa moves around the group from one expense to the next instead of always landing on the same person (today `_split` gives it to the lowest UUIDs every time). Deterministic and explainable: "Babu pays 1 paisa more on this expense".
- A participant with weight 0 is listed with share 0 (allowed for `SHARES`; for `EQUAL` they are simply not included).

Worked: `allocate(100000, [A,B,C equal], rotation 0)` → A 33,334, B 33,333, C 33,333. With rotation 1 → B gets the extra paisa. `allocate(10001, [A weight 2, B weight 1])` → A 6,667, B 3,334 (B's remainder 2 beats A's 1).

### 13.2 Equal, unequal, percentage, share and custom splits

```text
function split(amount, method, entries, rotation):
    require amount > 0
    require entries not empty, participants unique, all active (or included by an organiser edit)
    if method == EQUAL:   return allocate(amount, [(p, pos, 1) for p in entries], rotation)
    if method == SHARES:  require each value integer 0..99 and sum > 0
                          return allocate(amount, [(p, pos, value)], rotation)
    if method == PERCENT: bp = each value * 100 exactly (reject more than 2 decimals)
                          require sum(bp) == 10000
                          return allocate(amount, [(p, pos, bp)], rotation)
    if method == EXACT:   paisa = parse each value; require each >= 0 and sum(paisa) == amount
                          return paisa, []
```

Payers use the same rules as `EXACT` (each > 0, sum = amount); a single payer is the default.

### 13.3 Net balance

```text
function net_balances(expenses, settlements):
    net = map participant -> 0
    for e in expenses where not deleted:
        for (p, paid) in e.payers:  net[p] += paid
        for (p, share) in e.shares: net[p] -= share
    for s in settlements where s.state == CONFIRMED:
        net[s.from] += s.amount        # paying reduces what you owe
        net[s.to]   -= s.amount        # receiving reduces what you are owed
    check sum(net) == 0, else raise LedgerInvariantError (never assert)
    return net
```

Pending, rejected and voided settlements do not count. In SQL the same figure is one grouped query over payers, shares and confirmed settlements (fixes B10), which the engine then checks.

### 13.4 Creditors and debtors

Creditors: `net > 0`, sorted by amount descending, then `position`. Debtors: `net < 0`, sorted the same way by absolute value.

### 13.5 Settlement recording

```text
function record_settlement(viewer, direction, counterparty, amount, ack_overpay):
    lock ledger
    require ledger OPEN (or viewer is a former participant settling an existing debt)
    from, to = (viewer, counterparty) if direction == PAID else (counterparty, viewer)
    require from != to, both participants of this ledger
    pair_debt = debt from `from` to `to` in the current suggestion
               (if none, 0)
    if amount > max(pair_debt, -net[from]) and not ack_overpay: error OVERPAY_NOT_ACKNOWLEDGED
    state = CONFIRMED if direction == RECEIVED else PENDING
    insert settlement(client_id unique), ledger event, seq += 1
    if PENDING: notify receiver (ledger.settlement_to_confirm)
```

A settlement to someone outside the suggestion is allowed (fixes B3): it changes both nets, and the next suggestion recomputes from the new nets.

### 13.6 Explanation of a balance and of a transfer

For participant `p`: list every non-deleted expense where `p` paid or shared, with `paid`, `share`, method and the extra-paisa note, then confirmed settlements. The four sums give the equation `paid − share + sent − received = net` shown on screen 7.

For a transfer `X → Y ৳k`: "X's net is −k₁ (owes), Y's net is +k₂ (is owed). The fewest payments that settle the group put ৳k from X to Y. This does not change anyone's total." When X never transacted with Y directly, add: "X owes the group; Y is owed by the group. Paying Y directly saves a payment." (Answers the confusion Splitwise's help page describes.)

### 13.7 Debt simplification

#### 13.7.1 Problem

Given integer nets summing to zero, find the fewest transfers that bring all to zero. With `k` non-zero nets, `k − 1` transfers always suffice. The minimum is `k − g`, where `g` is the largest number of disjoint **zero-sum subgroups** the nets can be partitioned into. Finding it is NP-hard in general ([Patcaş, "The debts' clearing problem: a new approach", Acta Univ. Sapientiae Informatica 3(2), 2011](https://arxiv.org/abs/1111.3663)), but tours have at most 30 members and usually far fewer non-zero balances, so an exact method is cheap for realistic sizes.

#### 13.7.2 Algorithm

```text
function minimise_transfers(net):
    items = [(p, v) for p, v in net if v != 0] sorted by participant position
    k = len(items)
    if k == 0: return []
    if k > 16: return greedy(items), optimal = false

    # exact: dynamic programming over subsets, O(2^k * k)
    sum[mask]  = sum of values of the items in mask (built incrementally)
    best[0] = 0
    for mask in 1 .. 2^k - 1:
        best[mask], pick[mask] = max over i in mask of best[mask without i]   # ties: smallest i
        if sum[mask] == 0: best[mask] += 1
    # walk back from the full set; every time the remaining set sums to zero, a group closes
    groups = []; current = []; mask = full
    while mask != 0:
        i = pick[mask]; current.append(i); mask = mask without i
        if sum[mask] == 0: groups.append(current); current = []
    transfers = concat(greedy(group) for group in groups)   # each group of size m gives m - 1 transfers
    return transfers, optimal = true

function greedy(items):
    creditors = items with v > 0 sorted (v desc, position asc)
    debtors   = items with v < 0 sorted (|v| desc, position asc)
    i = j = 0; out = []
    while i < len(debtors) and j < len(creditors):
        x = min(|debtors[i].v|, creditors[j].v)
        out.append(debtors[i].p -> creditors[j].p, x)
        reduce both by x; advance whichever reached zero
    return out
```

- 2^16 = 65,536 subsets × 16 steps ≈ 1 million operations: a few milliseconds in Python. Above 16 non-zero balances the greedy method is used and the screen says "fewest found" instead of "minimum".
- Deterministic: same nets give the same transfers on server and device.
- Suggestions are **computed on read**, never stored; they change whenever an expense or settlement changes (as in Splitwise).

#### 13.7.3 Why the current greedy method is not enough (B8)

Nets: A +600, B +400, C −300, D −300, E −400 (BDT). Today's code gives 4 transfers: E→A 400, D→A 200, D→B 100, C→B 300. The exact method finds 3: E→B 400, D→A 300, C→A 300, because {B, E} and {A, C, D} are zero-sum groups. Verified by script against brute-force partitioning on 3,000 random cases (section 18.5).

### 13.8 Settlement states

```mermaid
stateDiagram-v2
    [*] --> PENDING: payer records I paid
    [*] --> CONFIRMED: receiver records I received
    PENDING --> CONFIRMED: receiver confirms
    PENDING --> REJECTED: receiver says not received
    PENDING --> VOIDED: recorder withdraws
    CONFIRMED --> VOIDED: recorder or organiser voids, both notified
    REJECTED --> [*]
    VOIDED --> [*]
    CONFIRMED --> [*]
```

Only `CONFIRMED` counts in balances. There is no automatic confirmation after a timeout. [Rec; owner may prefer auto-confirm after 7 days, U-3]

### 13.9 Budget comparison

```text
function compare(plan_snapshot, tour, expenses, participants):
    if plan_snapshot is null:
        if tour.budget_min_bdt and tour.budget_max_bdt:
            days = tour.end_date - tour.start_date + 1
            planned_pp = (min * days, max * days)            # per person, assumption AM-6
            planned_total = planned_pp * active_participants
        else: return "no plan"
    else:
        planned lines = plan_snapshot.lines (exact decimal strings)
        group lines by COMPARISON_GROUP[category] (section 16.4)
        planned_total = plan_snapshot.total {low, expected, high}
    actual by group = sum(amount_paisa) of non-deleted expenses mapped to the same group
    per group: difference = actual - planned.expected;
               status = below_range | within_range | above_range (against low and high)
    remaining = planned.expected - actual_total
    per person: planned.per_person (from the snapshot), actual average = actual_total / participants,
                actual for me = sum of my shares
    warnings: party_differs (snapshot party != participants who shared),
              dates_differ, catalogue_changed (brief's catalogue_version != current), demo_data
```

Decimal arithmetic only; planner strings are parsed to `Decimal` and actuals converted from paisa (`Decimal(paisa) / 100`). Nothing is re-estimated or scaled: if the party size differs, the screen says so and links to the planner.

### 13.10 Financial consistency rules

1. Database: `amount_paisa > 0`; shares ≥ 0; payers > 0; deferred triggers: payers sum and shares sum equal the amount (shares trigger exists); settlement parties differ; `client_id` unique per ledger; `ledger_events` append-only.
2. Service: every write in one transaction under the ledger lock; `expected_version` on edits; validation before insert.
3. Engine: net sum zero checked on every read (exception, not `assert`, B9).
4. Nightly job: for every open ledger, recompute nets from raw rows and compare with a fresh engine run; mismatches raise an operations alert (System Monitoring Dashboard health panel).

### 13.11 Edge cases

| Case | Behaviour |
|---|---|
| Pays but does not participate | Payer row with the full amount, no share row (or share 0). Net = +amount. Example: A pays ৳900 for B and C → B −450, C −450, A +900; transfers C→A 450, B→A 450. |
| Participates but pays nothing | Share row only. Net negative by the share. |
| Leaves the group | `left_at` set, `include_in_new = false`; existing shares and payments stay; balance and suggestions still include them; they keep read and settle access (CS-A7). New expenses cannot include them (`PARTICIPANT_INACTIVE`) except an organiser's edit of an expense dated before `left_at`. |
| Expense edited after a settlement | Allowed. Settlements are against balances, not expenses, so nothing breaks; the edit is in the history; affected people are notified with their balance before and after; a confirmed settlement may now overpay, which shows as a reverse balance. |
| Expense deleted | Soft delete; excluded from nets; restorable; notified like an edit. |
| Two users add expenses at once | Both commit; the ledger lock orders them; `seq` 43 and 44; no conflict, because creates never overwrite. |
| Two users edit the same expense | Second gets `409 STALE_VERSION` with the current version; the UI shows both and asks. |
| Rounding differences | Largest remainder; shares always add up; the extra paisa is named; percentages must total exactly 100.00. |
| Currency rate changes later | Stored `fx_rate` is never changed by the system; a user edit is recorded in history; balances use the stored BDT amount. |
| Duplicate sync requests | Same `Idempotency-Key` within 72 h replays the first response; after that the `client_id` unique constraint returns the stored expense (`duplicate_recovered`). |
| Participant deletes their account | `user_id` set null, label "Former tourmate", amounts unchanged (B6). |
| Settlement to someone not suggested | Allowed (B3); warning if it creates a reverse debt. |
| A participant both pays and is a companion's guardian | Companion's share is shown under the companion but counted in the guardian's net ([Rec]: `net` is computed for the guardian; the companion row is display-only). |
| Ledger closed with debts | Closing asks for confirmation; debts remain visible; settlements can still be recorded by "I received" to close them out. [A] |

---

## 14. Security and Privacy

### 14.1 Threats and controls

| Threat | Control |
|---|---|
| Reading another tour's money | Participant check on every route; `404` not `403`; RLS on with no client grants. |
| A member inflating what others owe | Authorship and history on every expense; affected people notified; flag and organiser resolution; organisers' edits attributed. |
| Fake "I paid you" | Payer-recorded settlements are pending until the receiver confirms (K6). |
| Duplicate writes from retries | Stable idempotency keys and `client_id` uniqueness. |
| Tampered offline data | The server validates every replayed operation exactly like an online one; the device cache is never trusted for balances. |
| CSRF | Existing synchronizer token on all cookie writes. |
| Payment data leakage | No account numbers or wallet fields anywhere; settlement method is a label; note fields warn on long digit runs (`LOOKS_LIKE_ACCOUNT_NUMBER` is a warning on the client and a validation error on the server for 11+ consecutive digits). [Rec] |
| Staff curiosity | No routine staff access; break-glass with reason, 60 minutes, audited (VUI 16.3). |
| XSS through descriptions | Text rendered as text (React), NFC-normalised, length-limited; no HTML. |

### 14.2 Permission matrix

| Action | Creator | Co-organizer | Tourmate | Former participant | Staff |
|---|---|---|---|---|---|
| View ledger, balances, history | Yes | Yes | Yes | Summary, own lines, own settlements | Break-glass only |
| Add expense | Yes | Yes | Yes | No | No |
| Edit or delete own expense | Yes | Yes | Yes | No | No |
| Edit or delete any expense | Yes | Yes | No | No | No |
| Flag an expense | Yes | Yes | Yes (affecting them) | Yes (affecting them) | No |
| Resolve a flag | Yes | Yes | No | No | No |
| Record settlement involving self | Yes | Yes | Yes | Yes | No |
| Record settlement between two others | Yes (pending) | Yes (pending) | No | No | No |
| Confirm or reject a settlement | Receiver only | Receiver only | Receiver only | Receiver only | No |
| Manage participants (companions, inclusion, weights) | Yes | Yes | No | No | No |
| Link plan (own Trip Brief) | Yes | Yes | No | No | No |
| Close ledger | Yes | Yes | No | No | No |
| Reopen ledger | Yes | No | No | No | No |

New `policy.can` actions: `expense.edit_own`, `expense.edit_any`, `expense.flag`, `expense.flag_resolve`, `settlement.record_self`, `settlement.record_others`, `ledger.participants`, `ledger.plan`, `ledger.close`, `ledger.reopen`.

### 14.3 Input validation

Pydantic models with unknown fields refused; decimal parsing of section 11.3; text NFC, trimmed, length limits; dates within tour dates ± 7 days; participants must belong to the ledger; enum values checked; body size limit (existing `PAYLOAD_TOO_LARGE`).

### 14.4 Financial data privacy

- Ledger data is personal data of the participants. It is visible only to participants (and former participants as in CS-A7).
- Not in analytics, not in logs, not in planner records. Aggregated, anonymised category totals may leave the ledger only by explicit consent of the organiser and all participants (Phase 5) and only as a candidate for staff review (Community.md bridge pattern), never automatically.
- Retention: ledger kept with the tour; hard-deleted with the tour at the end of its retention period [A]; a participant's account deletion anonymises their label immediately.
- Export (Phase 5): participants can download their own ledger as CSV.

### 14.5 Auditability

`expense_history` (full before and after), `ledger_events` (every change, append-only, with `seq`), `audit_events` for staff access. History is visible to participants.

### 14.6 API abuse prevention

Rate limits in the existing limiter (`app/limits.py`): ledger writes 60 per minute and 1,000 per day per member; reads 120 per minute; `ledger/changes` 30 per minute. Caps: 5,000 expenses and 2,000 settlements per ledger; 30 participants plus companions. Limits return `429 RATE_LIMITED` with `Retry-After`.

### 14.7 Secure invitations

Tour ledgers have no separate invitation: people enter through the existing, verified tour invitation and approval flow (VUI 11 and 12; codes rotate, invitations expire). If private ledgers are approved (7.8), their invitations must reuse the same design: single-use or expiring tokens sent in the body, never in a URL path that gets logged, revocable by the owner.

### 14.8 Backup and recovery

Postgres backups and restore tests follow PF (PF-27). After a restore, the nightly invariant job (13.10) runs before ledgers reopen for writes. Device outboxes survive a server restore; replays are safe because of `client_id`.

### 14.9 Offline conflict handling

Section 15.5.

---

## 15. Offline-First Strategy

### 15.1 What works offline

| Action | Offline | Note |
|---|---|---|
| Open the Budget tab, read balances, expenses, history already synced | Yes | From the device cache, with its age |
| Add, edit, delete, restore an expense | Yes | Queued |
| Record a settlement ("I paid", "I received") | Yes | Queued |
| Confirm or reject a settlement | Yes | Queued |
| Link a Trip Brief, manage participants, close the ledger | No | Organiser actions with wider impact need the server |
| Budget versus actual | Yes, if the plan snapshot is cached | Planner itself is not called |

### 15.2 Local persistence

IndexedDB `abhijatri-offline` moves to **version 4** with two stores (existing stores untouched):

```ts
// frontend/src/offline/db.ts (addition)
ledger_cache: {
  key: string;                       // tour public_id
  value: {
    tour_id: string; user_id: string;     // owner of this cache
    seq: number;                          // last server seq applied
    budget: BudgetView;                   // last GET /budget
    expenses: Record<string, ExpenseView>;
    settlements: Record<string, SettlementView>;
    plan_comparison: ComparisonView | null;
    synced_at: string;
  };
};
ledger_outbox: {
  key: string;                       // op_id (UUID)
  value: {
    op_id: string; tour_id: string; user_id: string;
    kind: 'expense.create' | 'expense.edit' | 'expense.delete' | 'expense.restore'
        | 'settlement.create' | 'settlement.answer';
    client_id: string | null;        // for creates: the expense or settlement client_id
    target_id: string | null;        // server id for edits (or the client_id of a queued create)
    base_version: number | null;     // expected_version for edits
    body: Record<string, unknown>;
    idempotency_key: string;         // generated once, reused for every retry
    state: 'WAITING' | 'SENDING' | 'NEEDS_ATTENTION' | 'SENT';
    attempts: number; last_error: { code: string; message: string } | null;
    created_at: string;
  };
  indexes: { by_tour: string; by_state: string };
};
```

Rules (aligned with the Offline guideline and requiring amendment AM-5):

1. Only the signed-in member's own tours. Both stores are cleared at sign-out (existing sign-out path) and when the server says the member no longer has access (`404` on `GET /budget`).
2. `navigator.storage.persist()` is requested when the first ledger is cached; the result is shown on screen 12 and never overstated (PF 18.2).
3. No service-worker caching of ledger responses: they stay `no-store`; the app writes the cache itself, as it does for Trip Briefs and chat.
4. A failed check never deletes local data; only a clear server answer does (Offline guideline 2.10).

### 15.3 Synchronisation

- **When:** on `online` events, on app focus, after any successful request, and on "Sync now". There is **no Background Sync API and no service-worker replay**; the app must be open, as with the chat outbox. (Offline guideline 2.6 forbids automatic submission for **reviews** because of their moderation and consent model; ledger entries have no such step, and the chat outbox already replays on reconnect. [A] The owner should confirm this reading with AM-5.)
- **Order:** oldest first, one at a time per tour, so an edit never overtakes its create. A queued edit of a queued create is **merged** into the create before sending.
- **Pull:** after the outbox is empty, `GET /ledger/changes?after_seq=<cache.seq>` and apply; on `full_resync` reload.
- **Optimistic display:** queued operations are applied to the cached ledger and recomputed with `ledgerEngine.ts`; the UI marks every affected number "provisional".

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Budget UI
    participant OB as ledger_outbox
    participant C as ledger_cache
    participant API as Server
    U->>UI: Add expense while offline
    UI->>OB: put op (client_id, idempotency_key, WAITING)
    UI->>C: apply provisional change, recompute balances locally
    Note over UI: chip shows 1 waiting
    UI->>UI: online event
    loop each WAITING op, oldest first
        UI->>OB: mark SENDING
        UI->>API: request with the stored idempotency_key
        alt 2xx or replay or duplicate_recovered
            API-->>UI: server object and seq
            UI->>OB: mark SENT, then remove
        else 409 STALE_VERSION
            API-->>UI: current server version
            UI->>OB: mark NEEDS_ATTENTION with both versions
        else 4xx validation
            UI->>OB: mark NEEDS_ATTENTION with server message
        else network error or 5xx or 429
            UI->>OB: back to WAITING, retry with backoff (2s, 4s, 8s, max 60s)
        end
    end
    UI->>API: GET ledger/changes after_seq
    API-->>UI: changes and new seq
    UI->>C: replace provisional state with server state
    UI-->>U: chip shows Synced
```

### 15.4 Duplicate prevention

1. The `idempotency_key` is created **once** with the operation and stored with it; every retry reuses it (fixes B2).
2. Creates carry a `client_id`; the server's unique constraint makes a replay after the 72-hour idempotency window return the stored object instead of a duplicate.
3. The Save button is disabled while saving (M1-37 lesson).

### 15.5 Conflict resolution

| Conflict | Resolution |
|---|---|
| Edit of an expense someone else changed | `NEEDS_ATTENTION`; show theirs and mine field by field; "Keep theirs" discards the local op; "Apply mine again" re-sends with the new `expected_version`. Never automatic. |
| Edit of an expense someone deleted | `NEEDS_ATTENTION` "Deleted by Nila"; options: discard, or ask an organiser to restore. |
| Create that refers to a participant who has since left | `NEEDS_ATTENTION` with `PARTICIPANT_INACTIVE`; edit the split and resend. |
| Settlement answer to a settlement already voided | Server `409 INVALID_TRANSITION`; local op discarded with a notice. |
| Ledger closed meanwhile | `LEDGER_CLOSED`; ops kept for export; organiser may reopen. |
| Two offline creates | No conflict: both are kept (different `client_id`s). |

### 15.6 Recovery

- The outbox survives reloads and app updates (IndexedDB, versioned upgrade that never drops ledger stores).
- "Export unsynced entries" downloads the outbox as JSON (with the tour title) so that nothing is lost if a phone is wiped after a failed sync; an "Import" on screen 12 re-queues them with the same `client_id`s, so importing twice is harmless.
- Clearing the cache never clears the outbox without a separate confirmation.

---

## 16. Integration with the Existing Cost Estimator

### 16.1 Boundary

| Concern | Owner | Splitter's role |
|---|---|---|
| Estimating prices, units, seasons, confidence | Cost Planner (`planner/engine.py`, frozen rules) | None. Never calls the engine. |
| Saving an estimate | Trip Briefs (`/trip-briefs`) | Reads a brief once, by its owner, to copy its snapshot. |
| Recalculating | `POST /trip-briefs/{id}/recalculate` | Links to the planner; the organiser re-links the new snapshot if they want. |
| Actual spending, splits, balances | Cost Splitter | Owner. |
| Planned range on the tour | Tour (`budget_min_bdt`, `budget_max_bdt`) | Fallback plan. |

This keeps the planner's guarantees intact: no personal data enters an estimate (Cost-Planner 15), estimates stay reproducible, and the frozen rule set is not touched.

### 16.2 Linking a plan

```mermaid
sequenceDiagram
    actor O as Organiser
    participant UI as Budget UI
    participant API as ledger routes
    participant BR as planner.briefs
    participant DB as Postgres
    O->>UI: Link a Trip Brief
    UI->>API: GET /trip-briefs (existing, own briefs)
    O->>UI: choose brief
    UI->>API: PUT /tours/{id}/budget/plan {source TRIP_BRIEF, brief_id}
    API->>BR: owned(session, organiser, brief_id)
    BR-->>API: brief (or 404)
    API->>API: check brief destination is a tour destination
    API->>DB: copy estimate, rules_version, catalogue_version into ledger (no notes, no contacts)
    API->>DB: ledger event plan.linked
    API-->>UI: comparison
```

The snapshot is a copy, so the comparison stays stable if the organiser later edits, recalculates or deletes the brief.

### 16.3 What is compared

- **Totals:** planned low, expected, high (exact planner strings, displayed with the planner's rounding to ৳10) versus actual (exact paisa).
- **Per person:** planner `per_person` versus actual average and the viewer's own shares. The planner divides by its own `n`; the screen warns when that differs from the number of people who actually shared costs.
- **Shared versus individual:** the planner's `shared_expected` and `individual_expected` are shown beside the actual split of expenses with more than one sharer versus one sharer (informational).
- **Remaining budget:** planned expected − actual.

### 16.4 Category mapping

| Comparison group | Planner categories | Expense categories (new) | Legacy expense values |
|---|---|---|---|
| Transport | `intercity_transport`, `local_transport` | `intercity_transport`, `local_transport` | `TRANSPORT` |
| Accommodation | `accommodation` | `accommodation` | `STAY` |
| Food | `food` | `food` | `FOOD` |
| Entry fees and permits | `entry_fee`, `guide_permit` | `entry_fee`, `guide_permit` | `ENTRY` |
| Activities | `activity` | `activity` | (none) |
| Other | `other` | `other` | `OTHER` |

Transport is compared as one group because legacy rows cannot say which kind of transport they were; new rows keep the finer category for the expense list.

### 16.5 Tour range fallback

When no brief is linked, the tour's `budget_min_bdt` to `budget_max_bdt` is treated as **per person per day** [A, AM-6] and multiplied by tour days and by active participants for the group total. There is no category breakdown in this mode.

### 16.6 Feedback to the planner (Phase 5, consent only)

After a ledger is closed, the organiser may offer "Help improve estimates": every participant must agree; the server then creates an anonymised record (destination, dates, party size, tier if linked, category totals in whole BDT, no names, no descriptions) as a **candidate** for staff, who may use it as held-out validation data (Cost-Planner 14) or turn it into a moderated `community_report` price through the normal provenance flow. Never automatic.

---

## 17. Development Roadmap

Each phase is releasable behind the existing `tours_budget` flag. Phase 1 hardens what exists before anything is added.

### Phase 1: Core ledger, participants and splits (MVP)

| Item | Detail |
|---|---|
| Deliverables | Migration `0026_ledger` (ledgers, participants, payers, ledger events, new columns, backfill); `ledger_engine.py` (allocation, net, greedy kept for now) and `ledgerEngine.ts` with shared vectors; decimal parsing (B1); stable idempotency keys (B2); former-participant access (B5); account-deletion safety (B6); split methods and multiple payers (B7); `MODULE_LOCKED` (B11); Pydantic schemas; screens 1, 3 (read-only), 5, 6, 10; Bangla and English strings; planner categories. |
| Dependencies | Tours (built), `tours_budget` flag, idempotency (built), notification registry (built). |
| Risks | Backfill on live data; legacy body compatibility; Bangla digit input parsing. |
| Acceptance | Shares and payers always add up (DB-enforced); every amount parse test passes; offline-free flows work in Bangla and English with Bangla digits; a retried create never duplicates; a member who left still sees their balance; AC-19 still holds. |
| Testing | Unit (engine, parser), migration test with legacy fixtures, API tests, authorisation tests, vitest for `money.ts` and `ledgerEngine.ts`, shared vectors in both. |

### Phase 2: Balances, minimum transfers and settlements

| Item | Detail |
|---|---|
| Deliverables | Exact transfer minimisation with greedy fallback (B8); explanation endpoint and "Why?" sheet; settlement states, answer endpoint, any-counterparty settlements, overpay acknowledgement (B3); deprecate `expenses.settled` (B4); invariant as exception plus nightly check (B9); aggregated SQL (B10); screens 7, 8, 9; notifications `ledger.*`; flags. |
| Dependencies | Phase 1. |
| Risks | Users confused by pending settlements; notification volume. |
| Acceptance | All settlement vectors of 18.5 pass on server and client; suggested transfers never exceed `k − 1` and equal the brute-force minimum for k ≤ 10 on random tests; receivers can confirm or reject; nightly check reports zero mismatches on staging. |
| Testing | Property-based tests (Hypothesis is already in `backend/.hypothesis`), API state-machine tests, notification tests. |

### Phase 3: Cost Planner integration

| Item | Detail |
|---|---|
| Deliverables | `PUT /budget/plan`, `GET /budget/comparison`, category mapping, tour-range fallback, screen 11, welcome sheet with "Link a Trip Brief". |
| Dependencies | Phase 1 categories; Trip Briefs (built); owner decision AM-6 (meaning of the tour range). |
| Risks | Planner prices are placeholders until E02 to E05 research is done; demo data must be labelled (`is_demo`). |
| Acceptance | Linking another member's brief is `404`; snapshot unaffected by later brief changes; comparison numbers match hand calculations for EX01 with sample actuals; planner tests (PLN-E01-*) still pass unchanged. |
| Testing | Integration tests with planner fixtures (`planner_examples.json`), privacy test that notes and contacts are never copied. |

### Phase 4: Offline-first and synchronisation

| Item | Detail |
|---|---|
| Deliverables | IndexedDB v4 stores, outbox, flush, conflict UI, `GET /ledger/changes`, screen 12, export and import of unsynced entries, storage persistence status. |
| Dependencies | Phases 1 and 2; owner approval of AM-5. |
| Risks | IndexedDB upgrade on old devices; Safari storage eviction; partial sync. |
| Acceptance | Offline test group X (18.7) passes on a throttled mid-range Android phone and on iOS Safari; zero duplicates across 100 forced retries; a conflict is never resolved silently. |
| Testing | `fake-indexeddb` unit tests (already a dev dependency), Playwright offline tests, manual field test at a low-signal location. |

### Phase 5: Reporting, receipts and international currency

| Item | Detail |
|---|---|
| Deliverables | Foreign-currency entry with frozen rates (CS-E2 to E4); optional reference rates (after U-6); receipt photos via the media pipeline (quarantine, EXIF strip, private bucket, participants only); CSV export; per-category and per-day charts; consented feedback to the planner (16.6); private ledgers if the owner approves 7.8. |
| Dependencies | Phases 1 to 4; owner decisions U-1, U-6; storage costs. |
| Risks | Rate source licensing; receipt images containing personal data; scope creep. |
| Acceptance | Stored rates never change without a user edit; receipts never public; export matches balances to the paisa. |
| Testing | Currency and rounding vectors, media security tests (reuse review media tests), export reconciliation test. |

```mermaid
flowchart LR
    P1["Phase 1: ledger, participants, splits, hardening"] --> P2["Phase 2: balances, minimum transfers, settlements"]
    P2 --> P3["Phase 3: Cost Planner comparison"]
    P2 --> P4["Phase 4: offline and sync"]
    P3 --> P5["Phase 5: currency, receipts, reports"]
    P4 --> P5
```

---

## 18. Testing Strategy

### 18.1 Layers

| Layer | Tool (existing) | Focus |
|---|---|---|
| Unit, backend | pytest, Hypothesis | `ledger_engine` allocation, nets, transfers, parsing, comparison |
| Unit, frontend | vitest, `fake-indexeddb` | `money.ts`, `ledgerEngine.ts`, `ledgerStore.ts` |
| Shared vectors | `backend/tests/ledger_examples.json` read by both | Server and device give identical results |
| Integration | pytest with Postgres (CI) | Triggers, locks, migrations, backfill |
| API | FastAPI test client | Contracts, errors, idempotency, rate limits |
| UI | vitest + Testing Library; Playwright | Forms, states, Bangla digits, accessibility, offline |
| Records | `tools/test-records` recorder and `Docs/Testing/Test-Cases.md` | Traceability IDs `CS-*` |

### 18.2 Unit tests (selection)

| ID | Test | Expected |
|---|---|---|
| CS-U01 | Parse `"1200"`, `"1,200.50"`, `"১২০০.৫০"` | 120000, 120050, 120050 paisa |
| CS-U02 | Parse `"10.005"`, `"1e3"`, `"-5"`, `"NaN"`, `"0"` | `TOO_PRECISE`, `INVALID_VALUE`, `OUT_OF_RANGE`, `INVALID_VALUE`, `OUT_OF_RANGE` |
| CS-U03 | Parse `"0.29"` (regression guard: in binary floating point `0.29 * 100` is `28.999999999999996`, so a truncating parser would give 28) | 29 paisa |
| CS-U04 | Engine module imports | No `sqlalchemy`, `fastapi`, `httpx` (purity, like PLN-E01-07) |

### 18.3 Split and rounding tests

| ID | Input | Expected shares (paisa) |
|---|---|---|
| CS-R01 | ৳1,000.00 equal among A, B, C; rotation 0 | A 33,334; B 33,333; C 33,333 |
| CS-R02 | Same, rotation 1 | A 33,333; B 33,334; C 33,333 |
| CS-R03 | ৳1,000.00 percent 50 / 30 / 20 | 50,000; 30,000; 20,000 |
| CS-R04 | ৳100.00 percent 33.33 / 33.33 / 33.34 | 3,333; 3,333; 3,334 |
| CS-R05 | ৳100.00 percent 33.33 / 33.33 / 33.33 | `MUST_ADD_UP` (99.99%) |
| CS-R06 | ৳1,001.00 shares 2 / 1 / 1 | 50,050; 25,025; 25,025 |
| CS-R07 | ৳100.01 shares A 2, B 1 | A 6,667; B 3,334 (B's remainder 2 > A's 1) |
| CS-R08 | ৳500.00 exact 200 / 200 / 100.01 | `MUST_ADD_UP` |
| CS-R09 | Property: any amount 1 to 10^8, any 1 to 31 weights | Sum of shares = amount; each share within 1 paisa of exact proportion |

### 18.4 Net balance tests

| ID | Scenario | Expected net (BDT) |
|---|---|---|
| CS-N01 | Rafi pays ৳2,400, shared Rafi and Nila (existing T-11) | Rafi +1,200.00; Nila −1,200.00; transfer Nila → Rafi 1,200.00 |
| CS-N02 | A pays ৳900 for B and C only | A +900; B −450; C −450 |
| CS-N03 | ৳3,000 paid A 2,000 and B 1,000, equal among A, B, C | A +1,000; B 0; C −1,000; transfer C → A 1,000 |
| CS-N04 | CS-N01 then Nila records "I paid ৳1,200" (pending) | Unchanged until Rafi confirms; then both 0 |
| CS-N05 | CS-N01 then Nila pays ৳1,500 and Rafi confirms with overpay acknowledged | Rafi −300; Nila +300 |

### 18.5 Settlement engine tests (representative, with expected results)

**CS-S01: four friends in Cox's Bazar** (amounts in BDT; equal splits; rotations 0 to 3):

| Expense | Paid by | Shared by | Amount |
|---|---|---|---|
| Hotel | Anika | All 4 | 4,800.00 |
| Bus | Babu | All 4 | 3,600.00 |
| Dinner | Chandni | Anika, Babu, Chandni | 1,500.00 |
| Boat | Dipu | All 4 | 1,000.00 |

Expected nets: Anika +1,950.00; Babu +750.00; Chandni −1,350.00; Dipu −1,350.00 (sum 0). Expected transfers (minimum, 3): Dipu → Anika 1,350.00; Chandni → Anika 600.00; Chandni → Babu 750.00.

**CS-S02: greedy is not minimal.** Nets A +600, B +400, C −300, D −300, E −400. Expected: 3 transfers (E → B 400; D → A 300; C → A 300), `transfers_optimal: true`. The current code's 4 transfers fail this test.

**CS-S03: chain.** A owes B 20, B owes C 20 (nets A −20, B 0, C +20). Expected: A → C 20, one transfer.

**CS-S04: already settled.** All nets 0. Expected: no transfers, "Everyone is settled".

**CS-S05: large group fallback.** 20 participants with non-zero nets. Expected: greedy used, ≤ 19 transfers, `transfers_optimal: false`, all nets zero after applying.

**CS-S06: invariants (property-based).** For random ledgers: transfers bring every net to 0; count ≤ k − 1; count equals the brute-force minimum for k ≤ 10; result is identical for the same input (determinism) and identical between Python and TypeScript.

(CS-S01 and CS-S02 were checked with a script that implements the pseudocode of section 13 and a brute-force partition search over 3,000 random ledgers on 13 December 2026.)

### 18.6 Currency tests (Phase 5)

| ID | Input | Expected |
|---|---|---|
| CS-C01 | USD 12.34 at 122.4500 BDT/USD | 1,511.033 → ৳1,511.03 (151103 paisa), half up |
| CS-C02 | JPY 1,000 (exponent 0) at 0.8123 | ৳812.30 |
| CS-C03 | Rate edited from 122.45 to 121.00 | New BDT amount; history shows both rates; other expenses unchanged |
| CS-C04 | Nightly job runs | No stored rate or BDT amount changes |

### 18.7 Offline synchronisation tests (group X)

| ID | Scenario | Expected |
|---|---|---|
| CS-X01 | Add expense offline, reconnect | One server expense; chip shows Synced |
| CS-X02 | Response lost after server commit; retry | Replay (`Idempotent-Replayed: true`); one expense |
| CS-X03 | Retry after 73 hours (key expired) | `duplicate_recovered: true`; still one expense |
| CS-X04 | Edit offline while another member edits online | `NEEDS_ATTENTION` with both versions; nothing overwritten |
| CS-X05 | Create then edit offline | Merged into one create |
| CS-X06 | Sign out with waiting items | Warning; on confirm, stores cleared |
| CS-X07 | Export then import unsynced entries twice | Server holds each entry once |
| CS-X08 | Browser refuses persistent storage | Screen 12 says storage may be cleared by the browser |

### 18.8 Authorisation tests

| ID | Actor | Action | Expected |
|---|---|---|---|
| CS-Z01 | Member of another tour | `GET /tours/{id}/budget` | 404 |
| CS-Z02 | Tourmate | Edit another's expense | 403 `FORBIDDEN` |
| CS-Z03 | Co-organizer | Edit another's expense | 200, history names the co-organizer |
| CS-Z04 | Tourmate | Confirm a settlement addressed to someone else | 403 |
| CS-Z05 | Former participant | Add expense | 403; record "I received" | 201 |
| CS-Z06 | Staff without break-glass | Any ledger route | 404 |
| CS-Z07 | Organiser | Link another member's Trip Brief | 404 |
| CS-Z08 | Anyone | Write without CSRF token | 403 `CSRF_INVALID` |

### 18.9 Concurrent update tests

| ID | Scenario | Expected |
|---|---|---|
| CS-K01 | 20 parallel creates on one ledger | 20 expenses, `seq` strictly increasing with no gaps, nets sum to 0 |
| CS-K02 | Two parallel edits, same `expected_version` | One 200, one 409 `STALE_VERSION` |
| CS-K03 | Member leaves while another adds an expense including them | Either the expense commits first (they are included) or `PARTICIPANT_INACTIVE`; never a half state |
| CS-K04 | Same `Idempotency-Key` sent twice concurrently | One commit; the other replays or gets `IDEMPOTENCY_REQUEST_IN_PROGRESS` |

### 18.10 UI tests

Bangla default with Bangla digits on every amount; English toggle without refetch (M1-08 lesson); 360 px layout without horizontal scroll; 44 px targets; keyboard-only flow for add expense and settle; screen-reader labels on owe and owed; reduced motion; contrast AA in both themes; all four states (empty, loading, success, error) of each screen in section 8.

---

## 19. Risks and Technical Trade-offs

### 19.1 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Backfill corrupts live balances | Low | High | Dry-run on a staging copy; compare old and new nets per tour before switching reads; keep legacy columns one release |
| Users distrust "simplified" transfers | Medium | Medium | "Why?" explanations; payments to anyone allowed |
| Pending settlements never confirmed | Medium | Low | Reminders; receiver can record "I received"; owner may choose auto-confirm (U-3) |
| Offline data lost on device wipe | Medium | Medium | Visible waiting count, export, persistence request |
| Planner prices are placeholders | High (now) | Medium | Show `is_demo` and confidence; comparison labelled "estimate" |
| Notification fatigue | Medium | Low | 30-minute digests; in-app by default |
| Scope creep into payments | Low | High | Constraint 3.4.1; no payment fields; Execution rule 11 |

### 19.2 Trade-offs taken

| Choice | Alternative | Why this one |
|---|---|---|
| BIGINT paisa | `NUMERIC(14,2)` (PF 11.3) | Already shipped; integer maths is exact and simple on both server and client; recorded as AM-4 |
| Exact minimisation ≤ 16, greedy above | Always greedy; always exact | Exact is cheap at tour sizes and fixes a visible promise (VUI 13.3.3); greedy bounds the cost |
| Suggestions computed, not stored | Store debts per pair | No stale data; Splitwise does the same |
| Per-ledger row lock | Serializable isolation; per-expense locks only | Simple, deadlock-free with the tour lock order, negligible contention |
| Client-generated `client_id` | Server-only ids | Offline creates with permanent duplicate protection |
| BDT-only ledger | Multi-currency balances | Domestic focus; Splitwise keeps currencies apart and still confuses users |
| No simplification toggle | Splitwise-style toggle | Avoids the confusion Splitwise documents; explanations instead |
| Copy of planner snapshot | Live link to the brief | Comparison stays stable and private; no coupling to planner internals |

### 19.3 What this design does not do

Payments, bank or wallet links, receipt OCR, budgeting for individuals outside tours (unless 7.8 is approved), changes to the Cost Planner rules.

### 19.4 Unresolved assumptions and owner decisions

| ID | Question | Recommendation |
|---|---|---|
| U-1 | Private ledgers from a Trip Brief for ordinary Members (7.8)? | Decide before Phase 5; not needed earlier |
| U-2 | Organisers may edit any expense (AM-1)? | Yes, with history and notification |
| U-3 | Payer-recorded settlements wait for the receiver; auto-confirm after N days? | Wait, no auto-confirm |
| U-4 | Device cache of ledgers (AM-5) and replay on reconnect (15.3)? | Yes, same as chat and Trip Briefs |
| U-5 | Tour budget range means per person per day (AM-6)? | Yes, matches code and VUI example |
| U-6 | Reference exchange-rate source for Phase 5 | Manual rates first; pick a licensed source only if users ask |
| U-7 | Former participants' access lasts until settled or 90 days after the tour | As stated in CS-A7 |
| U-8 | Ledger retention period | Same as the tour's retention; 2 years assumed |
| U-9 | Record AM-4 (BIGINT paisa) in `Decisions.md` | Yes |

---

## 20. References and Source Links

### 20.1 Competitor and market sources (read 4 to 13 December 2026)

1. Splitwise, App Store listing: <https://apps.apple.com/us/app/splitwise/id458023433>
2. Splitwise Help Center, "What is Simplify Debts?": <https://kb.splitwise.com/balances-and-expenses/what-is-simplify-debts>
3. IT Voice, "Splitwise has introduced restrictions on the number of free expenses users can add" (30 Dec 2023): <https://www.itvoice.in/splitwise-has-introduced-restrictions-on-the-number-of-free-expenses-users-can-add>
4. Tricount features page: <https://www.tricount.com/en/features>
5. Tricount, App Store listing: <https://apps.apple.com/us/app/tricount/id349866256>
6. Tricount Help Center article (participants, currencies, removed participants): <https://help.tricount.com/d/61447>
7. TechCrunch, "Bunq to acquire group expenses app Tricount" (3 May 2022): <https://techcrunch.com/2022/05/03/bunq-to-acquire-group-expenses-app-tricount/>
8. Splid, App Store listing: <https://apps.apple.com/gb/app/splid-split-group-bills/id991473495>
9. Settle Up, App Store listing: <https://apps.apple.com/app/id737534985>
10. Settle Up tips (debt minimisation, weights, exchange rates, Group Premium): <https://settleup.io/tips>
11. TravelSpend, App Store listing: <https://apps.apple.com/us/app/id1434284824>
12. Wanderlog, travel budget and expense splitting page: <https://wanderlog.com/travel-budget-expense-splitting-app>
13. Wanderlog, App Store listing: <https://apps.apple.com/app/id1476732439>
14. The Business Standard, "Bangladesh handles over 8% of global daily mobile money transactions in 2024" (24 Jul 2025): <https://www.tbsnews.net/economy/bangladesh-handles-over-8-global-daily-mobile-money-transactions-2024-1196341>
15. C. Patcaş, "The debts' clearing problem: a new approach", Acta Universitatis Sapientiae, Informatica 3(2), 2011: <https://arxiv.org/abs/1111.3663>

### 20.2 Internal sources

`Features/Verified Users Interface.md` (13.1 to 13.3, 16.3, AC-19), `Features/Verified Users Interface Architechture.md` (4, 5.5, 6, 12, 16), `Features/Cost-Planner.md`, `Features/Platform-Foundation.md` (11.3, 18, 19), `Features/Execution.md`, `Docs/api/API.md` (1 to 3, 5.24), `Docs/Offline-Frontend-Guideline.md` (2), `Docs/Design.md`, `Docs/Decisions.md` (2026-11-22 palette), `Docs/UI-Architecture.md` (1.1, 2.1), `Docs/ISSUES_M1_FRONTEND.md` (treated as the audit report), `Docs/Testing-and-Implementation-Irfan.md` (T-11), and the code files listed at the top of this document.
