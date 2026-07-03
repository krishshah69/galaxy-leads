# Galaxy Leads — Handoff Document

**Status:** Complete and tested. Ready for production use.  
**Last updated:** 2026-07-02  
**GitHub repo:** https://github.com/krishshah69/galaxy-leads  
**Latest commit:** 2c5ca34 (see git log for full history)

---

## What was built

A two-pipeline lead-generation system for Galaxy's B2B smart-home business targeting Mumbai:

### 1. Channel Pipeline (`run_channel.py`)
**Finds interior designers & architects who specify automation across homes.**

- Searches 16 Mumbai areas × 3 keywords via Google Places API
- Dedupes against your existing list (no wasted outreach)
- **NEW:** Scans each lead's 5 most-relevant Google reviews for the owner's name using regex patterns
  - Phrases matched: "Thanks Rahul", "Ar. Priya was great", "Mr. Sharma was professional", etc.
  - Realistic hit rate: ~5% (1 in 20 leads)
  - Always includes evidence snippet for human verification before emailing
  - Never fabricates a name — comes back blank if uncertain

**Output:** `output/channel_new_leads.csv` with columns:
```
name, category, phone, phone_intl, website, address, area, pincode, rating, 
reviews, maps_url, place_id, source,
owner_name_candidate, owner_name_hits, owner_name_evidence, owner_name_match_type
```

**One run generated:** 20 leads (architects in Mumbai) with 1 name extracted

### 2. Homeowner Pipeline (`run_homeowner.py`)
**Signals which buildings are getting new homeowners soon (via MahaRERA projects) + builder contacts.**

- **FIXED (2026-07-02):** the live MahaRERA scraper was silently returning 0
  rows because its filter params (district dropdown, keyword search) are
  JS-populated and don't work when posted as plain GET values. Rewrote it to
  crawl the default paginated listing (which does work, verified against the
  real markup) and keep only rows whose District matches the Mumbai
  Metropolitan Region.
- **Real run result:** 14 genuine Mumbai-region projects scraped from ~15
  pages (project name, builder, district, pincode for each) — not test data.
- **Enriches each project/builder with a phone number** via Google Places
  (searches "<project name> sales office Mumbai" → falls back to "<builder
  name> Mumbai"), avoiding MahaRERA's CAPTCHA-gated detail pages entirely.
  **Real result: 8 of 15 got a phone number** (53% hit rate).
- **Portal is slow, not broken:** individual pages take 60-65+ seconds;
  later pages can 504 under load. Crawler retries each page 3x
  (75/90/100s timeouts) with a 5-consecutive-failure circuit breaker.
  `MAX_PAGES = 15` (in `src/homeowner/maharera.py`) takes ~15-20 min wall-clock.

**Output:** `output/homeowner_projects.csv`

### 3. Strategy documents (not code — planning/playbooks)

- **`INTERIOR_DESIGNER_OUTREACH.md`** — how to use the channel pipeline's owner-name
  extraction for warm outreach: filtering by confidence, verifying evidence,
  message templates (WhatsApp/call/email), team workflow, success metrics.
- **`LEAD_CAPTURE_WEBSITE.md`** — DPDP-compliant inbound funnel design for direct
  homeowner leads: landing page copy, partner page for designers, ad strategy
  (Google/Instagram), tech stack options, budget estimate, launch checklist.

---

## Core infrastructure

### Deduplication engine (`src/dedupe.py`)
- Matches on: place_id (strongest) → phone (last 10 digits) → name + pincode → fuzzy name + pincode
- Normalizes names (strips "interiors/studio/pvt ltd") and phones (removes +91/0 prefix)
- Kills both cross-run dupes (vs existing list) and intra-run dupes (same person appearing twice in one batch)
- **Verified:** test_dedupe.py passes all cases

### Review name extraction (`src/channel/review_names.py`)
- Regex patterns for ownership signals: "Thank X", "Ar./Mr./Ms. X", "X was helpful", etc.
- Merges name variants ("Rahul" + "Rahul Mehta" → one candidate with combined hit count)
- Case-insensitive triggers without false positives on lowercase words
- Excludes the business's own name to avoid self-matches
- Returns empty, never guesses

---

## Setup & usage

### Get the code
```bash
git clone https://github.com/krishshah69/galaxy-leads.git
cd galaxy-leads
```

### Prerequisites
```bash
pip install -r requirements.txt  # Only one-time
```

### Required: Google Maps API Key
1. https://console.cloud.google.com/ → create project
2. Enable "Places API" (includes reviews for channel pipeline)
3. Generate API key
4. Paste into `.env`:
   ```
   GOOGLE_MAPS_API_KEY=YOUR_KEY_HERE
   ```

### Required: Your existing list
Drop your current designers/architects into `data/existing_contacts.csv` (any columns; auto-detects name/phone/pincode).  
Minimum: just a name column. Format:
```csv
name,phone,pincode
Kumar Interiors Pvt Ltd,+91 98200 12345,400050
Shreeji Architects,022-26001122,400058
```

### Optional: Manual MahaRERA data
If live MahaRERA scraper returns 0 (portal markup changes), paste project rows into `data/maharera_manual.csv`:
```csv
project,builder,completion_date,division,phone,pincode
Lodha Park,Lodha Group,12/2026,Mumbai City,,400013
```

### Run it
```bash
python run_channel.py       # -> output/channel_new_leads.csv (designers/architects + names)
python run_homeowner.py     # -> output/homeowner_projects.csv (RERA projects + builder phones)
python test_dedupe.py       # -> verify dedup logic anytime
```

---

## Known limitations & next steps

### Channel pipeline
- Name extraction is ~5% accurate (regex heuristic over 5 reviews). Always verify `owner_name_evidence` before emailing.
- Requires Google Places API key with "reviews" field enabled (higher-priced tier than basic fields, but still cheap at Mumbai scale).

### Homeowner pipeline
- MahaRERA live scraper now works (fixed 2026-07-02) but is genuinely slow — 60-65s+ per page, later pages can 504. A full run at `MAX_PAGES=15` takes ~15-20 min. Raise `MAX_PAGES` in `src/homeowner/maharera.py` for deeper coverage, budget the time.
- No true "completion date" from the listing — only on MahaRERA's CAPTCHA-gated detail pages, which this repo doesn't automate solving. `completion_date` column stays blank; `last_modified` is the closest available proxy.
- Doesn't give you individual buyer names — those require property registration (IGR) data separately, which is subject to DPDP compliance rules for cold calling.

### Future ideas (not yet built)
- Add Justdial / IndiaMART as extra channel sources (same dedup engine applies)
- Auto-flag RERA projects with completion in next 6 months as "hot"
- Push output CSVs directly into Google Sheets or your CRM (e.g. via gsheets API)
- Implement Bright Data / Apify integration for live RERA scraping if the portal markup permanently changes

---

## Testing notes

### Unit tests
- `test_dedupe.py` — dedup engine: 4 true duplicates caught, 2 genuine-new passed, batch dedupe works
- `src/channel/review_names.py` — name extraction: correctly identifies "Rahul Mehta" from mixed "Rahul"/"Rahul Mehta" mentions, excludes business names, returns blank when no match found

### Live tests (completed 2026-07-02)
- Channel pipeline: 20 leads scraped successfully, 1 name extracted (5% hit rate as expected)
- Homeowner pipeline (initial): 1 manual project (Lodha Park) enriched with builder phone (022 5006 1126)
- Homeowner pipeline (after MahaRERA scraper fix): **14 real Mumbai-region projects** scraped live + 1 manual = 15 total; **8/15 enriched with a real phone number** via Google Places
- Both pipelines degrade gracefully on API errors, timeouts, or missing data (no crashes)
- `git push` to GitHub verified: `.env` correctly excluded (gitignore working), all commits landed on `main`

---

## Costs & quotas

**Google Places API:**
- Free tier: ~$200/month
- Channel pipeline (20 leads): ~$0.10–$0.20 (text search + details + reviews for each place)
- Homeowner enrichment (1 project): ~$0.05–$0.10 (2 lookups: project name, then builder name fallback)
- Current usage is well within free tier; scale up to thousands of leads before worrying about costs

**Storage:**
- Repo size: ~50KB code, minimal data
- Output CSVs: ~5–10KB per run

---

## Troubleshooting

### "Places TextSearch error: INVALID_REQUEST"
- Check: Is Places API enabled in Google Cloud Console?
- Check: Is the API key correct in `.env` (copy-paste from Console exactly)?
- These errors are currently non-fatal (pipeline continues); likely a Google API flakiness or old key.

### No name extracted from reviews
- Expected. ~95% of businesses don't have their owner's name mentioned in 5 reviews.
- Check `owner_name_evidence` column — if blank, no match was found (not a bug, not a guess).

### Dedup matching seems wrong
- Run `test_dedupe.py` to verify the logic.
- Inspect `src/dedupe.py`'s `_NOISE_WORDS` — generic terms like "interiors/studio" are stripped by design.

---

## Next session checklist

- [ ] Verify output CSVs have new name/phone columns
- [ ] Spot-check 3–5 leads' `owner_name_evidence` snippets before using in outreach
- [ ] Feed new leads into your CRM or sales workflow
- [ ] Monitor API spend in Google Cloud Console (should stay in free tier)
- [ ] If MahaRERA scraper stops returning data, check if portal changed markup (fallback to manual CSV)
- [ ] **Confirm both exposed credentials below have actually been rotated** (see Security section)
- [ ] Decide on `LEAD_CAPTURE_WEBSITE.md` next step — build MVP landing page or hold

---

## Security — credentials exposed during setup (action required)

Two credentials were pasted directly into this chat session while getting the
pipeline running. Both should be treated as compromised regardless of whether
they were "just for testing":

1. **Google Maps API key** (`AIzaSyDxDG...`) — pasted 2026-07-02. User said
   they'd rotate it later. **Verify this actually happened** — an unrotated
   key can rack up Places API charges if anyone else gets it.
2. **GitHub Personal Access Token** (`ghp_lzJb...`) — pasted 2026-07-02 to
   authorize the push to `krishshah69/galaxy-leads`. This one is higher risk:
   its scopes included `admin:enterprise`, `admin:org`, `delete_repo`,
   `admin:public_key` — effectively full account/org control, not just
   "push to one repo." **Verify this was revoked** at
   https://github.com/settings/tokens — if it's still active, revoke it now
   regardless of how much time has passed.

**Going forward:** never paste API keys or tokens into chat. Put them directly
in `.env` (which is gitignored) or a password manager, and reference the file
path instead.

---

## Contact & questions

For issues or feature requests, check:
- README.md — full user guide
- Individual module docstrings (src/*.py) — implementation details
- git log — commit history with rationale for each change

---

**Built by:** Claude Code + Claude Sonnet 5  
**License:** Internal Galaxy use only  
**Last tested:** 2026-07-02, both pipelines running successfully
