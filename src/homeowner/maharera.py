"""
Homeowner-signal source: MahaRERA registered projects in the Mumbai region.

What this gives you (legally, public data):
    - project name, promoter (builder) name & contact
    - location + completion / proposed-completion date
    - number of units

Why it matters: a project whose completion date is in the next 6-12 months is a
building full of *incoming new homeowners* — the exact moment interiors and
automation get decided. It also hands you the builder as a direct B2B lead.

IMPORTANT — read this before running:
  MahaRERA's public search (maharera.maharashtra.gov.in) is a JavaScript form
  that changes periodically and sometimes shows a captcha. There is no stable
  official JSON API. This module ships with a best-effort HTTP scraper, but if
  the portal markup has shifted you have two robust fallbacks:

    A) Managed scraper: point Bright Data / Apify at the search result pages
       (set BRIGHTDATA_API_KEY in .env) — handles JS + captcha for you.
    B) Manual export: MahaRERA lets you browse results; paste the rows you want
       into data/maharera_manual.csv and the pipeline will pick them up.

The individual *buyer* names (who actually bought which flat) are NOT here —
that lives in property-registration data. See registration_notes() below.
"""

from __future__ import annotations

import csv
import os

import requests

SEARCH_RESULT_URL = "https://maharera.maharashtra.gov.in/projects-search-result"

# Mumbai region divisions as MahaRERA labels them.
MUMBAI_DIVISIONS = ["Mumbai City", "Mumbai Suburban", "Thane"]


def collect(manual_csv: str = "data/maharera_manual.csv", verbose: bool = True) -> list[dict]:
    """Return builder/project candidate records.

    Tries the live portal first; always merges in any manual CSV export so you
    can top up with rows you copied by hand. Never raises on network failure —
    it degrades to whatever the manual CSV holds.
    """
    records: list[dict] = []

    live = _try_live_search(verbose=verbose)
    records.extend(live)

    manual = _load_manual(manual_csv)
    if verbose:
        print(f"  MahaRERA: {len(live)} from live portal, {len(manual)} from manual CSV")
    records.extend(manual)
    return records


def _try_live_search(verbose: bool) -> list[dict]:
    """Best-effort hit against the public search. Returns [] if the shape changed."""
    out: list[dict] = []
    for division in MUMBAI_DIVISIONS:
        try:
            resp = requests.get(
                SEARCH_RESULT_URL,
                params={"division": division, "project_status": "Ongoing"},
                headers={"User-Agent": "Mozilla/5.0 (GalaxyLeads research bot)"},
                timeout=30,
            )
            if resp.status_code != 200:
                if verbose:
                    print(f"    MahaRERA {division}: HTTP {resp.status_code} (use manual/Bright Data fallback)")
                continue
            parsed = _parse_result_html(resp.text, division)
            if verbose:
                print(f"    MahaRERA {division}: parsed {len(parsed)} rows")
            out.extend(parsed)
        except requests.RequestException as exc:
            if verbose:
                print(f"    MahaRERA {division}: network error ({exc}) — skipping")
    return out


def _parse_result_html(html: str, division: str) -> list[dict]:
    """Extract project rows from the search-result HTML.

    Kept intentionally lightweight (regex, no bs4 hard dependency). If MahaRERA
    changes its markup this returns [] rather than crashing — that's the signal
    to switch to the manual CSV or a managed scraper.
    """
    import re

    rows: list[dict] = []
    # Project cards on the results page expose a data attribute per project.
    # This pattern targets the common "project-card" block; adjust if needed.
    blocks = re.findall(r'<div class="[^"]*project[^"]*card[^"]*">(.*?)</div>\s*</div>', html, re.S | re.I)
    for b in blocks:
        name = _first(re.findall(r'project[-_ ]?name[^>]*>([^<]+)<', b, re.I))
        promoter = _first(re.findall(r'promoter[^>]*>([^<]+)<', b, re.I))
        completion = _first(re.findall(r'(\d{2}[/-]\d{2}[/-]\d{4})', b))
        if not name:
            continue
        rows.append({
            "project": name.strip(),
            "builder": (promoter or "").strip(),
            "completion_date": completion,
            "division": division,
            "phone": "",
            "pincode": _first(re.findall(r'\b(\d{6})\b', b)),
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
