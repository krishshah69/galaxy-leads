"""
Homeowner-signal source: MahaRERA registered projects in the Mumbai region.

What this gives you (legally, public data, confirmed working):
    - MahaRERA registration number, project name, promoter (builder) name
    - taluka/location, district, pincode, last-modified date

What this does NOT give you: a phone number or a true completion date. Those
only live on each project's detail page, which is gated behind a real CAPTCHA
modal (confirmed by rendering it in a headless browser) — this module does
not automate solving that, regardless of the data being public. See
run_homeowner.py, which instead enriches phone numbers via Google Places.

How the live scraper actually works (verified against the real site 2026-07):
  The search-results page at maharera.maharashtra.gov.in/projects-search-result
  is plain server-rendered HTML (a Drupal Views listing) — no JS, no CAPTCHA,
  no login needed to read it. BUT its exposed filters (project_district,
  project_state, keys) don't apply when passed as plain GET parameters (the
  district dropdown is populated by JS after selecting a state, and posting
  the raw text label back returns "No Records Found"). Standard pagination
  (?page=N) DOES work.

  So instead of filtering server-side, this scrapes the default (unfiltered,
  all-Maharashtra) paginated listing and keeps only rows whose District field
  matches MUMBAI_DIVISIONS. This is slower than a server-side filter would be
  but it's real, verified, working data — not a guess at broken parameters.

If MahaRERA changes this markup again, _parse_result_page() will start
returning [] (it never crashes) — that's your signal to fall back to:
    A) Managed scraper: point Bright Data / Apify at the same URL pattern
       (set BRIGHTDATA_API_KEY in .env).
    B) Manual export: paste rows into data/maharera_manual.csv.

The individual *buyer* names (who actually bought which flat) are NOT here —
that lives in property-registration data. See registration_notes() below.
"""

from __future__ import annotations

import csv
import html
import os
import re

import requests

SEARCH_RESULT_URL = "https://maharera.maharashtra.gov.in/projects-search-result"

# MahaRERA's own "District" field values for the Mumbai Metropolitan Region.
MUMBAI_DIVISIONS = ["Mumbai City", "Mumbai Suburban", "Thane", "Palghar", "Raigad"]

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

# One page = 10 projects. Crawling stops early once MAX_MATCHES Mumbai-region
# projects are found, or MAX_PAGES is hit — whichever comes first.
#
# IMPORTANT — this portal is genuinely slow, not just occasionally: every page
# observed took 60-65+ seconds to respond, even on a fresh request with no
# prior traffic (verified across pages 0, 2, 3, 5). This is normal for this
# site, not a sign something's broken. At ~65s/page, MAX_PAGES=15 already
# takes ~15 minutes for one run. Raise it for a deeper sweep (48,777 total
# projects statewide as of 2026-07; Mumbai-region rows appeared at roughly
# 1-in-4 in testing) but budget the wall-clock time accordingly.
MAX_PAGES = 15
MAX_MATCHES = 300


def collect(manual_csv: str = "data/maharera_manual.csv", verbose: bool = True,
            max_pages: int = MAX_PAGES, max_matches: int = MAX_MATCHES) -> list[dict]:
    """Return builder/project candidate records for the Mumbai region.

    Crawls the live portal's paginated listing first; always merges in any
    manual CSV export so you can top up with rows you copied by hand. Never
    raises on network failure — degrades to whatever the manual CSV holds.
    """
    records: list[dict] = []

    live = _crawl_live_listing(max_pages=max_pages, max_matches=max_matches, verbose=verbose)
    records.extend(live)

    manual = _load_manual(manual_csv)
    if verbose:
        print(f"  MahaRERA: {len(live)} from live portal, {len(manual)} from manual CSV")
    records.extend(manual)
    return records


def _crawl_live_listing(max_pages: int, max_matches: int, verbose: bool) -> list[dict]:
    """Page through the default (unfiltered) listing, keeping Mumbai-region rows."""
    matched: list[dict] = []
    seen_reg_nos: set[str] = set()
    target_districts = {d.lower() for d in MUMBAI_DIVISIONS}
    consecutive_failures = 0

    for page in range(max_pages):
        if len(matched) >= max_matches:
            if verbose:
                print(f"    MahaRERA: hit max_matches ({max_matches}) at page {page}, stopping")
            break

        # The portal is consistently slow (60-65s+ per page is normal here,
        # confirmed across multiple fresh pages — not a rate-limit signal).
        # Retry a few times with a longer timeout before giving up on this
        # one page — but don't let one bad page kill the whole crawl; only
        # abort after several pages in a row fail outright.
        page_html = None
        for attempt, timeout in enumerate((75, 90, 100)):
            try:
                resp = requests.get(
                    SEARCH_RESULT_URL,
                    params={"page": page},
                    headers={"User-Agent": USER_AGENT},
                    timeout=timeout,
                )
                if resp.status_code == 200:
                    page_html = resp.text
                    break
                if verbose:
                    print(f"    MahaRERA page {page}: HTTP {resp.status_code} (attempt {attempt + 1})")
            except requests.RequestException as exc:
                if verbose:
                    print(f"    MahaRERA page {page}: {exc} (attempt {attempt + 1})")

        if page_html is None:
            consecutive_failures += 1
            if verbose:
                print(f"    MahaRERA page {page}: gave up after retries, skipping")
            if consecutive_failures >= 5:
                if verbose:
                    print(f"    MahaRERA: {consecutive_failures} pages failed in a row — stopping crawl")
                break
            continue
        consecutive_failures = 0

        rows = _parse_result_page(page_html)
        if not rows:
            if verbose:
                print(f"    MahaRERA page {page}: 0 rows parsed (markup may have changed) — stopping crawl")
            break

        for row in rows:
            if row["district"].lower() not in target_districts:
                continue
            if row["reg_no"] in seen_reg_nos:
                continue
            seen_reg_nos.add(row["reg_no"])
            matched.append(row)

        if verbose and page % 10 == 0:
            print(f"    MahaRERA page {page}: {len(matched)} Mumbai-region matches so far")

    return matched


def _parse_result_page(page_html: str) -> list[dict]:
    """Extract project rows from one search-result page.

    Verified against the real markup (2026-07): each project is a
    <div class="row shadow p-3 mb-5 bg-body rounded"> block. Anchoring on the
    "# P<regno>" marker (unique per project) avoids needing to balance nested
    divs — we just slice from one anchor to the next.
    """
    rows: list[dict] = []
    anchors = list(re.finditer(r'<p class="p-0">\s*#\s*(P\d+)\s*</p>', page_html))
    for i, m in enumerate(anchors):
        start = m.start()
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(page_html)
        block = page_html[start:end]

        name = _first(re.findall(r'<h4 class="title4"><strong>([^<]+)</strong>', block))
        builder = _first(re.findall(r'<p class="darkBlue bold\s*">([^<]+)</p>', block))
        location = _first(re.findall(
            r'<em class="fa-solid fa-location-dot"></em>\s*([^<]+?)\s*</a>', block))
        pincode = _first(re.findall(r'Pincode</div>\s*<p>([^<]*)</p>', block))
        district = _first(re.findall(r'District</div>\s*<p>([^<]*)</p>', block))
        last_modified = _first(re.findall(r'Last Modified</div>\s*<p>([^<]*)</p>', block))

        if not name:
            continue
        rows.append({
            "reg_no": m.group(1),
            "project": html.unescape(name).strip(),
            "builder": html.unescape(builder).strip(),
            "location": html.unescape(location).strip(),
            "district": html.unescape(district).strip(),
            "pincode": pincode.strip(),
            "last_modified": last_modified.strip(),
            # Not available from the listing (only on the CAPTCHA-gated detail
            # page) — left blank rather than guessed. run_homeowner.py fills
            # `phone` in separately via Google Places.
            "completion_date": "",
            "division": district.strip(),
            "phone": "",
            "source": "maharera_live",
        })
    return rows


def _load_manual(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    out: list[dict] = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            low = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
            out.append({
                "project": low.get("project") or low.get("project name") or low.get("name", ""),
                "builder": low.get("builder") or low.get("promoter") or low.get("developer", ""),
                "completion_date": low.get("completion_date") or low.get("completion date") or low.get("completion", ""),
                "division": low.get("division") or low.get("location", ""),
                "phone": low.get("phone") or low.get("contact", ""),
                "pincode": low.get("pincode") or low.get("pin", ""),
                "source": "maharera_manual",
            })
    return out


def _first(seq: list[str]) -> str:
    return seq[0] if seq else ""


def registration_notes() -> str:
    return (
        "To get ACTUAL new-buyer names (not just projects), you need Maharashtra "
        "property-registration (sale-deed) data from IGR:\n"
        "  - Official: https://freesearchigrservice.maharashtra.gov.in (clunky, "
        "per-document, no bulk export, no phone numbers)\n"
        "  - Aggregators (paid, clean, bulk): Zapkey, Propstack, CRE Matrix, "
        "IndexTap — they resell registration data by building/period.\n"
        "  - Phone numbers are NOT in registration data; enrich separately and "
        "mind DPDP consent before cold-calling individuals."
    )
