# Galaxy Leads — Mumbai new-home & channel lead engine

Two pipelines that produce **de-duplicated** lead lists for Galaxy's B2B
smart-home business, targeting Mumbai:

1. **Channel pipeline** (`run_channel.py`) — interior designers & architects
   (the people who actually *specify* home automation). Source: Google Places.
   Also attempts to guess the owner/contact's **first name from Google reviews**
   for warmer outreach — see below.
2. **Homeowner-signal pipeline** (`run_homeowner.py`) — MahaRERA projects
   finishing soon (= incoming new homeowners) + the builders behind them.

Both automatically **remove anyone already on your existing list**, so every
run gives you only *new* contacts.

---

## The strategy (why it's built this way)

The buying chain is: **homeowner buys → hires interior designer → designer/owner
picks automation.** For a B2B seller, chasing individual homeowners is the
hardest, lowest-ROI, and most legally-restricted path. The volume buyers sit one
layer up — **designers, architects, and builders** — who spec automation across
many homes. So:

- **Sell through the channel** (designers/architects/builders) → `run_channel.py`
  + the builder list from `run_homeowner.py`.
- **Use homeowner signals for timing** (which buildings finish when) → the
  MahaRERA project list.
- **Direct buyer names** (who bought which flat) come from property-registration
  data — see [Getting direct buyer data](#getting-direct-buyer-data-igr).

> ⚠️ **DPDP Act 2023:** business contacts (designers, builders) are fine to cold-
> contact. Individual homeowners' personal numbers from scraped/registration data
> are restricted — get consent (e.g. via an opt-in landing page) before calling.

---

## Setup

```bash
cd galaxy-leads
python -m venv .venv && .venv\Scripts\activate      # optional but recommended
pip install -r requirements.txt
copy .env.example .env                               # then edit .env
```

Get a **Google Maps API key**: https://console.cloud.google.com/ → create a
project → enable **Places API** → Credentials → API key → paste into `.env`.
(Google gives ~$200/month free usage, which covers a lot of Mumbai leads.)

### Drop in your existing list

Put the designers/architects you already have into
`data/existing_contacts.csv`. Any column names work — the loader auto-detects
name / phone / pincode / place_id columns. Minimum: a name column. Example:

```csv
name,phone,pincode
Kumar Interiors Pvt Ltd,+91 98200 12345,400050
```

Everything the scraper finds is checked against this file, so you never get a
contact you already have.

---

## Run it

```bash
python run_channel.py       # -> output/channel_new_leads.csv
python run_homeowner.py     # -> output/homeowner_projects.csv
```

Check the dedupe engine anytime:

```bash
python test_dedupe.py
```

---

## How de-duplication works

`src/dedupe.py` normalizes before comparing, then matches strongest-signal-first:

| Layer | Rule | Example caught |
|------|------|----------------|
| 1 | same Google `place_id` | exact same Maps listing |
| 2 | same phone (last 10 digits, +91/0 stripped) | `+91 98200 12345` == `098200-12345` |
| 3 | same normalized name **and** pincode | `Kumar Interiors Pvt Ltd` == `kumar interiors` @ 400050 |
| 4 | fuzzy name ≥ 90 **and** same pincode | `Elegant Home Design` ≈ `Elegant Home Designs` |

Generic words (`interiors`, `studio`, `pvt ltd`, `architects`, …) are stripped so
they don't cause false "matches" or hide real ones. Same-name shops in different
pincodes are correctly kept as separate leads.

---

## Guessing an owner's name from Google reviews

`run_channel.py` scans each new lead's Google reviews (via `src/channel/review_names.py`)
for phrases like *"Thanks Rahul"*, *"Ar. Priya Shah was great"*, or *"Mr. Sharma
was very professional"*, and adds four columns to the output:

| Column | Meaning |
|---|---|
| `owner_name_candidate` | best-guess name |
| `owner_name_hits` | how many separate reviews mentioned that name (1 = weak guess, 2+ = real signal) |
| `owner_name_evidence` | the review snippet it came from — **read this before emailing anyone** |
| `owner_name_match_type` | which trigger phrase matched (honorific / thanks / praised / etc.) |

**Read this before using it:** it's a regex heuristic over Google's own up-to-5
"most relevant" reviews per place (official Place Details API — not scraping
the Maps page, which would violate Google's ToS). In testing it found a real
name on roughly 1 in 5 leads; the rest correctly come back blank rather than
guessing. It can occasionally grab a happy *client's* name instead of the
studio's designer, or pick up a reviewer's typo of the real name (e.g. "Pram"
for "Prem"). Always glance at `owner_name_evidence` before addressing an email
to that name — it takes 5 seconds and avoids the exact credibility hit you're
trying to build.

Note: fetching reviews moves Google Place Details into a higher-priced API
tier than the basic phone/address lookup — still cheap at Mumbai-scale, but
worth knowing if you significantly widen `MUMBAI_AREAS` or `SEARCH_TERMS`.

---

## Getting direct buyer data (IGR)

MahaRERA gives you projects & builders, **not** individual buyer names. Those
live in Maharashtra property-registration (sale-deed) data:

- **Official (free, clunky):** https://freesearchigrservice.maharashtra.gov.in —
  per-document, no bulk export, no phone numbers.
- **Aggregators (paid, clean, bulk):** Zapkey, Propstack, CRE Matrix, IndexTap —
  they resell registration data filtered by building/period. Best for "who just
  bought in <new building>".
- Phone numbers are **not** in registration data — enrich separately, and get
  consent before contacting individuals (DPDP).

### How the live MahaRERA scraper actually works (fixed & verified 2026-07)

The search-results page's own filters (district dropdown, keyword search)
silently fail when queried directly — MahaRERA's district list is populated by
JS after picking a state, so posting the raw text label back returns "No
Records Found." Standard pagination (`?page=N`) does work, though, so
`src/homeowner/maharera.py` instead crawls the default (unfiltered,
all-Maharashtra) listing and keeps only rows whose District matches the Mumbai
Metropolitan Region — real server-rendered HTML, no CAPTCHA, no JS needed for
the listing itself (only individual project *detail* pages are CAPTCHA-gated,
see below).

**Real numbers from a verified run:** 14 genuine Mumbai-region projects
scraped in ~15 pages (builder name, district, pincode for each), 8 of 15 then
got a real phone number via the Google Places enrichment below.

**Heads up — this portal is slow, not broken:** individual pages routinely
take 60-65+ seconds to respond, and later pages can return HTTP 504 under
load (observed after ~page 10 in testing). The crawler retries each page up
to 3 times (75/90/100s timeouts) before skipping it, and gives up only after
5 consecutive full failures — so a slow government server doesn't kill the
whole run, but expect `MAX_PAGES = 15` (in `maharera.py`) to take roughly
15-20 minutes wall-clock. Raise `MAX_PAGES` for a deeper sweep, but budget the
time accordingly.

If you still want to top up with hand-picked rows, use the manual fallback:
paste rows into `data/maharera_manual.csv` (columns:
`project,builder,completion_date,division,phone,pincode`) — the pipeline
merges them in automatically. A managed scraper (Bright Data / Apify) is also
an option via `BRIGHTDATA_API_KEY` in `.env`, though it's no longer required
for basic project/builder data now that the live scraper works.

---

## Getting a phone number for each project/builder

MahaRERA's own project detail page (where the promoter's phone/email actually
live) is gated behind a real CAPTCHA modal — confirmed by rendering it in a
headless browser. This repo does **not** automate solving or bypassing that
CAPTCHA; that's a line we don't cross regardless of the data being public.

Instead, `run_homeowner.py` enriches each project/builder with a phone number
via Google Places (same source and same legitimacy as the channel pipeline):
it searches `"<project name> sales office Mumbai"`, and falls back to
`"<builder name> Mumbai"` if that finds nothing. This works because builders
list their site/sales office on Google Maps — real, public business contact
info, no CAPTCHA involved. Some projects won't have a discoverable listing;
their `phone` column stays blank rather than guessed.

This only runs if `GOOGLE_MAPS_API_KEY` is set in `.env` — without it, the step
is skipped and you still get the project/builder list, just without phones.
It's capped at `MAX_PHONE_LOOKUPS = 200` lookups per run (2 API calls each) in
`run_homeowner.py` — raise that constant once you're happy with match quality.

For a specific project you care about that doesn't get a Places match, the
manual path still works: open it on MahaRERA yourself, solve the one CAPTCHA,
and paste the promoter phone into `data/maharera_manual.csv`.

---

## Project layout

```
galaxy-leads/
  run_channel.py            channel pipeline (designers/architects)
  run_homeowner.py          homeowner-signal pipeline (RERA projects/builders)
  test_dedupe.py            proves the no-duplicates guarantee
  src/
    dedupe.py               normalization + matching engine  <-- the core
    io_utils.py             CSV writer
    channel/google_places.py    Google Places collector (+ lookup_single for one-off queries)
    channel/review_names.py     guesses owner/contact name from Google reviews
    homeowner/maharera.py       MahaRERA collector + IGR notes
    homeowner/enrich_phone.py   attaches phone numbers via Google Places
  data/
    existing_contacts.csv   <-- YOUR current list goes here
    maharera_manual.csv     optional manual RERA export
  output/                   generated lead CSVs land here
```

## Roadmap ideas
- Add Justdial / IndiaMART as extra channel sources (same dedupe applies).
- Auto-flag RERA projects with completion in the next 6 months as "hot".
- Push `output/*.csv` straight into a Google Sheet or your CRM.
