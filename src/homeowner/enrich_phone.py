"""
Attach a real phone number to each MahaRERA project/builder record via Google
Places — without ever touching MahaRERA's captcha-gated project detail pages.

Why this works: builders list their site office / sales office on Google Maps
under the project name (or their company name), because that's how buyers find
the show flat. That listing is public business data with a legitimate phone
number, same as the channel scraper already uses for designers/architects.

Strategy per record:
    1. Search "<project name> sales office Mumbai" — most specific, best hit
       rate when the project has any real-world footprint.
    2. If nothing matched, fall back to "<builder name> Mumbai" — finds the
       builder's head office instead of the specific project.
    3. If still nothing, leave phone blank — that project just isn't
       findable this way; it's not faked or guessed.
"""

from __future__ import annotations

import time

from src.channel import google_places


def enrich(records: list[dict], api_key: str, verbose: bool = True,
           max_lookups: int | None = None) -> list[dict]:
    """Return records with phone/website/place_id filled in where findable.

    max_lookups caps how many Google Places calls this run makes (2 calls per
    record: text search + details), so a large MahaRERA batch doesn't burn
    quota unexpectedly. None = no cap.
    """
    out: list[dict] = []
    lookups_done = 0

    for i, rec in enumerate(records):
        if max_lookups is not None and lookups_done >= max_lookups:
            out.append(rec)
            continue

        project = (rec.get("project") or "").strip()
        builder = (rec.get("builder") or "").strip()
        found: dict = {}

        if project:
            query = f"{project} sales office Mumbai"
            if verbose:
                print(f"  [{i+1}/{len(records)}] {query}")
            found = google_places.lookup_single(query, api_key)
            lookups_done += 1

        if not found and builder:
            query = f"{builder} Mumbai"
            if verbose:
                print(f"  [{i+1}/{len(records)}]   -> fallback: {query}")
            found = google_places.lookup_single(query, api_key)
            lookups_done += 1
            time.sleep(0.2)

        merged = dict(rec)
        if found:
            merged["phone"] = found.get("phone") or merged.get("phone", "")
            merged["phone_intl"] = found.get("phone_intl", "")
            merged["website"] = found.get("website", "")
            merged["maps_url"] = found.get("maps_url", "")
            merged["place_id"] = found.get("place_id", "")
            if not merged.get("pincode"):
                merged["pincode"] = found.get("pincode", "")
            merged["phone_match"] = found.get("matched_query", "")
        out.append(merged)

    matched = sum(1 for r in out if r.get("phone"))
    if verbose:
        print(f"  phone enrichment: {matched}/{len(out)} records got a phone number")
    return out
