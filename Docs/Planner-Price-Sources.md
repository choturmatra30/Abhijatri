# Cost planner: where the prices come from

**Gantt:** E02 to E05 (price research for the five destinations). **Researched:** 6 and 7 December 2026. **Second-person
review:** not done yet (the `reviewer` field of every record is empty).

The prices are in `backend/scripts/planner_seed/`, one file per destination plus `calendar.json` (government holidays).
Every record there has its own source text, link, publisher, date and method, and the API returns them with each
estimate line. This page holds the rules, the gaps and what to do next. The raw notes with excerpts are in
`backend/research/research_notes/`.

## 1. Rules used

| Rule                | How it is applied                                                                                                                                                                                         |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Legal basis         | Only facts (a fare, a fee, a date) are recorded, always with attribution. No text, table or image is copied. This is the team's reading, not legal advice.                                                |
| `official`          | A government tariff, fee or regulated fare: BRTA bus chart, Bangladesh Railway, Forest Department, district administration. Some were read in a newspaper or guide that reports them; the record says so. |
| `verified_operator` | An operator's or owners' association's own price list. Includes Bangladesh Parjatan Corporation rooms (a state hotel, but a commercial rate) and operator packages on the Forest Department portal.       |
| `community_report`  | National news or a dated travel guide, shown as "News or travel guide". `reports` is the number of independent publications. Prices made from travellers' own cost reports (#267) have the same type and are shown as "Cost shared by travellers" (#270). |
| Transport           | Return fares: two times the one-way fare, because the planner charges `per_person` once.                                                                                                                  |
| `expected`          | A published typical price. If only a range was published, its midpoint, and the source text says so.                                                                                                      |
| `verified_on`       | 7 December 2026 for live official pages read that day, otherwise the date of the source. Old sources are therefore shown as stale, with lower confidence.                                                 |
| No source, no price | Nothing was guessed. A missing required price shows as "no data" and makes the estimate incomplete (Cost-Planner D7).                                                                                     |

CNG capacity (3 people) is an assumption of the planner, marked in the records.

## 2. Coverage

| Destination  | Priced                                                                               | No trusted price found                                                                              |
| ------------ | ------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| Cox's Bazar  | Bus, train, flight, rooms, meals, transfers, CNG day, Himchari entry                 | Parasailing: left out because the district administration stopped it after a death on 1 August 2026 |
| Sajek Valley | Bus, cottages, meals, jeep, entry | Generator charge, Konglak guide |
| Sylhet       | Bus, train, economy and standard rooms, CNG day, Ratargul, Bholaganj, meals (economy is our estimate, see below) | Business-class bus, premium hotel, premium car |
| Sundarbans   | Bus, train, 3-day boat packages in three tiers, entry and guard fees and the trawler for a day visit | Speed boat hire, canopy walk, meals of a day visit |
| Bandarban | Bus, rooms, jeep day, Nilgiri entry, trekking guide (one travel guide), economy and standard meals | Premium meals, Nilachal and Meghla entry |

Added 24 December 2026 (#269):

- **Sundarbans day boat** (whole boat, one day, from Mongla): Karamjal Tk 1,000 to 2,000; Karamjal and Harbaria Tk 4,000
  to 5,000. Source: [Ekhon TV, 1 September 2026](https://ekhon.tv/lifestyle/6a96ac361c193cb1a3fa660d). Cross-check:
  [TravelerBD](https://travelerbd.com/places/sundarbans) says 1,500 to 2,500 and 4,000 to 6,000 for 15 to 20 people; the
  records use 15 per boat. Another report gives 8,000 to 15,000 for unnamed boats as far as Katka; it is a different
  trip and is not used. The boats are only for a 1-day trip, so a 3-day package never adds one.
- **Bandarban trekking guide**: around Tk 1,000 to 1,500 a day for the group at Thanchi or Boga Lake
  ([GoBangladesh, 22 July 2026](https://blog.gobangladesh.com.bd/2026/07/22/how-to-travel-to-keokradong/)). One travel
  blog, already stale, so confidence is low. No official rate was found. The item tells travellers to read the advisory first,
  because Ruma, Thanchi and Rowangchhari have been closed to tourists since December 2026.
- **Sylhet meals** (#247): standard Tk 290 to 550, median Tk 460, from the bills at six sit-down restaurants; premium
  Tk 1,200, one hotel buffet figure ([restaurant guide, updated 17 June 2026](https://sylhetnews7.blogspot.com/2026/01/restaurants-in-sylhet.html)).
- **Bandarban meals** (#247): Tk 200 to 400 for economy and standard. [TourVill, 24 August 2026](https://tourvill.com/bandarban-tour-cost/)
  gives Tk 1,000 to 2,000 for 5 meals when you arrange the trip yourself. We read it as one person's cost: the same
  table has single-seat bus fares, its lines add up to its total, and it is compared with a per-person package.
- **Sajek premium meals** (#247): Tk 300 to 350, set meals at Meghpolli Resort ([Resortian, 14 November 2026](https://www.resortian.com/blog/meghpolli-resort-sajek)).
- **"Other"** (tips, water, small purchases) stays unpriced on purpose. The accuracy check reports it separately.

Known limits:

- The Sundarbans package is always 3 days and 2 nights. For a longer or shorter stay the planner still uses that price.
- Flights change daily. The record is a range seen in March and November 2026, not a quote.
- No `peak` season dates: no trusted source gives dates or a surcharge. Weekends and holidays are scaled as the rules
  say.
- Islamic holidays depend on the moon and can move by a day.

## 3. Travel restrictions found during the research

Added as advisories in `backend/scripts/destination_seed_content.py`; the suggestions use them.

| Destination  | Advisory                                                                            | Check again      |
| ------------ | ----------------------------------------------------------------------------------- | ---------------- |
| Sajek Valley | Closed to tourists since 22 October 2026; no official reopening found by 1 December | 14 December 2026 |
| Cox's Bazar  | Parasailing stopped since 2 August 2026; no restart found                           | 7 January 2027   |
| Sundarbans   | Yearly closure, 1 June to 31 August; shown from 1 June 2027                         | 1 May 2027       |

## 4. Keeping it current

1. `GET /admin/planner/coverage` lists every missing, stale and expired price. Non-official prices go stale after 3
   months, official ones after 12.
2. Ask two or three restaurants in Sylhet, Sajek and Bandarban for a meal price: each meal price there has one source.
   Sylhet economy meals (added 24 Dec 2026, owner approved): **our estimate**, not a published meal price. Prothom Alo
   (21 Dec 2026) lists Panch Bhai Restaurant lunch and dinner dishes from Tk 155 to Tk 255 with rice and dal free; one
   dish with rice counts as one meal, expected = the median dish price (Tk 205). One restaurant, `reports` = 1, and the
   publisher field says "Our estimate", so the line shows it. Replace it with collected prices when the team has them.
3. Correct prices in the staff API or in the seed file, not both: loading a file again overwrites the records it made.

Loading real prices into a database (destinations first, demo prices out):

```
cd backend
uv run python scripts/seed_planner.py --validate-only
uv run python scripts/seed_destinations.py
uv run python scripts/seed_planner.py --remove-demo
uv run python scripts/seed_planner.py
```

Both seed scripts write to the database in `DATABASE_URL` and need `--force` in production. `seed_destinations.py`
replaces all guide entries, advisories and contacts of the five destinations, including changes staff made.

## 5. Google Maps

Google results are shown live and are never a price source. Its terms forbid storing or caching the results (a
`place_id` may be kept) and creating content from them, so no seed file, estimate or suggestion uses a Google price or
rating. See `Docs/api/API.md` 5.24.7 and `Docs/Decisions.md`, 7 December 2026.
