"""
Homeowner-signal pipeline: Mumbai projects finishing soon (= incoming new
homeowners) + the builders behind them, deduped against your existing list,
with phone numbers attached via Google Places where findable.

Usage:
    python run_homeowner.py

Reads:
    .env                           -> GOOGLE_MAPS_API_KEY (optional; enables phone enrichment)
    data/existing_contacts.csv     -> to avoid re-listing builders you know
    data/maharera_manual.csv       -> optional manual export (see README)

Writes:
    output/homeowner_projects.csv  -> projects + builders, new only, with phone where found

Note on phone numbers: MahaRERA's own project pages ARE captcha-gated, so this
pipeline does not scrape them for contact info (see src/homeowner/maharera.py
docstring). Instead it looks up each project/builder's sales-office listing on
Google Places, same as the channel pipeline — real business contacts, no
captcha involved. Some projects won't have a discoverable listing; phone stays
blank for those rather than guessed.
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))
from src.dedupe import filter_new, load_existing_keys
from src.homeowner import enrich_phone, maharera
from src.io_utils import write_csv

EXISTING = "data/existing_contacts.csv"
OUTPUT = "output/homeowner_projects.csv"
COLUMNS = ["project", "reg_no", "builder", "completion_date", "division", "location",
           "last_modified", "phone", "phone_intl", "website", "maps_url", "pincode",
           "phone_match", "source"]

# Safety cap on Google Places lookups per run (2 API calls per lookup).
# Raise this once you're happy with the cost/result quality.
MAX_PHONE_LOOKUPS = 200


def main() -> None:
    load_dotenv()
    api_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()

    print("1/4  Loading your existing list to dedupe against...")
    existing = load_existing_keys(EXISTING)
    print(f"     {len(existing)} existing contacts loaded")

    print("2/4  Collecting MahaRERA projects (Mumbai region)...")
    # For dedupe, treat 'builder' as the name key.
    raw = maharera.collect()
    candidates = [{**r, "name": r.get("builder") or r.get("project", "")} for r in raw]

    print("3/4  Removing builders/projects already known...")
    fresh = filter_new(candidates, existing)

    if api_key:
        print(f"4/4  Looking up phone numbers via Google Places (cap: {MAX_PHONE_LOOKUPS})...")
        fresh = enrich_phone.enrich(fresh, api_key, max_lookups=MAX_PHONE_LOOKUPS)
    else:
        print("4/4  Skipping phone enrichment (no GOOGLE_MAPS_API_KEY set in .env)")

    write_csv(fresh, OUTPUT, COLUMNS)
    print(f"\nDone. {len(fresh)} project/builder leads written to {OUTPUT}")
    print("\n--- Getting actual BUYER names ---")
    print(maharera.registration_notes())


if __name__ == "__main__":
    main()
