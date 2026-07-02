"""
Channel pipeline: find NEW interior designers & architects in Mumbai,
deduped against your existing list.

Usage:
    python run_channel.py

Reads:
    .env                      -> GOOGLE_MAPS_API_KEY
    data/existing_contacts.csv -> your current designers/architects (any columns)

Writes:
    output/channel_new_leads.csv  -> only contacts you don't already have
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))
from src.channel import google_places, review_names
from src.dedupe import filter_new, load_existing_keys
from src.io_utils import write_csv

EXISTING = "data/existing_contacts.csv"
OUTPUT = "output/channel_new_leads.csv"
COLUMNS = ["name", "category", "phone", "phone_intl", "website", "address",
           "area", "pincode", "rating", "reviews", "maps_url", "place_id", "source",
           "owner_name_candidate", "owner_name_hits", "owner_name_evidence",
           "owner_name_match_type"]


def main() -> None:
    load_dotenv()
    api_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    if not api_key:
        print("ERROR: set GOOGLE_MAPS_API_KEY in .env (copy .env.example). "
              "See README for how to get a key.")
        sys.exit(1)

    print("1/3  Loading your existing list to dedupe against...")
    existing = load_existing_keys(EXISTING)
    print(f"     {len(existing)} existing contacts loaded from {EXISTING}")

    print("2/3  Searching Google Places across Mumbai...")
    candidates = google_places.collect(api_key)

    print("3/4  Removing anyone already on your list (and intra-run dupes)...")
    fresh = filter_new(candidates, existing)

    print("4/4  Scanning each lead's Google reviews for an owner/contact name...")
    named = 0
    for rec in fresh:
        guess = review_names.extract_owner_candidate(
            rec.get("review_texts_raw", []), business_name=rec.get("name", ""))
        rec.update(guess)
        if guess["owner_name_candidate"]:
            named += 1
    print(f"     found a name candidate for {named}/{len(fresh)} leads "
          f"(heuristic — verify owner_name_evidence before using in outreach)")

    write_csv(fresh, OUTPUT, COLUMNS)
    removed = len(candidates) - len(fresh)
    print(f"\nDone. {len(fresh)} NEW leads written to {OUTPUT}")
    print(f"      ({removed} filtered out as duplicates of your existing list / each other)")


if __name__ == "__main__":
    main()
