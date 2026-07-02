"""
Pull interior designers & architects in Mumbai from the Google Places API.

Why Places API and not raw scraping:
  - It's the same data behind Google Maps, returned as clean JSON.
  - It legally includes the business phone number and website.
  - These are BUSINESSES (public contacts), so B2B outreach is DPDP-clean.

You need a Google Maps API key with "Places API" enabled (see .env.example).
Cost note: Text Search + Place Details is a few US cents per 1000 places;
the first ~$200/month of Google Maps usage is free, which covers a lot of
Mumbai leads. The script paginates and de-dupes by place_id automatically.
"""

from __future__ import annotations

import time

import requests

TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"

# Mumbai localities to sweep — Google Text Search is biased by the query text,
# so naming areas surfaces far more results than one city-wide query.
MUMBAI_AREAS = [
    "Bandra Mumbai", "Andheri Mumbai", "Juhu Mumbai", "Powai Mumbai",
    "Worli Mumbai", "Lower Parel Mumbai", "Malad Mumbai", "Goregaon Mumbai",
    "Borivali Mumbai", "Thane", "Navi Mumbai", "Chembur Mumbai",
    "Ghatkopar Mumbai", "Dadar Mumbai", "Colaba Mumbai", "Vile Parle Mumbai",
]

SEARCH_TERMS = ["interior designer", "interior design studio", "architect firm"]

DETAIL_FIELDS = "name,formatted_phone_number,international_phone_number,website,formatted_address,url,rating,user_ratings_total,reviews"
# NOTE: adding "reviews" moves Place Details into Google's higher-priced SKU
# tier ("Contact and Atmosphere Data") instead of the cheaper Basic tier.
# Check current Places API pricing before running this at large scale — it's
# still likely well inside the free monthly credit for a few hundred places,
# but it's no longer "a few cents per 1000" like the basic fields are.


def _text_search(query: str, api_key: str) -> list[dict]:
    """Run one Text Search query, following up to 3 pages of results."""
    results: list[dict] = []
    params = {"query": query, "key": api_key, "region": "in"}
    for _ in range(3):  # Google returns max 60 results (3 pages of 20)
        resp = requests.get(TEXT_SEARCH_URL, params=params, timeout=30)
        data = resp.json()
        status = data.get("status")
        if status not in ("OK", "ZERO_RESULTS"):
            raise RuntimeError(f"Places TextSearch error: {status} — {data.get('error_message', '')}")
        results.extend(data.get("results", []))
        token = data.get("next_page_token")
        if not token:
            break
        time.sleep(2)  # next_page_token needs a short delay before it's valid
        params = {"pagetoken": token, "key": api_key}
    return results


def _place_details(place_id: str, api_key: str) -> dict:
    resp = requests.get(
        DETAILS_URL,
        params={"place_id": place_id, "fields": DETAIL_FIELDS, "key": api_key},
        timeout=30,
    )
    data = resp.json()
    if data.get("status") != "OK":
        return {}
    return data.get("result", {})


def _pincode_from_address(address: str) -> str:
    import re

    m = re.search(r"\b(\d{6})\b", address or "")
    return m.group(1) if m else ""


def lookup_single(query: str, api_key: str) -> dict:
    """One text-search + details call for a specific query.

    Distinct from collect(): this doesn't sweep areas, it just answers "what's
    the top Google Places match for this exact query, and what's its phone
    number?" Used to enrich a MahaRERA project/builder name with a real phone
    number without touching MahaRERA's captcha-gated detail pages.

    Returns {} if nothing matched.
    """
    try:
        results = _text_search(query, api_key)
    except RuntimeError as exc:
        print(f"    ! {exc}")
        return {}
    if not results:
        return {}
    top = results[0]
    pid = top.get("place_id")
    if not pid:
        return {}
    details = _place_details(pid, api_key)
    address = details.get("formatted_address", top.get("formatted_address", ""))
    return {
        "name": details.get("name", top.get("name", "")),
        "phone": details.get("formatted_phone_number", ""),
        "phone_intl": details.get("international_phone_number", ""),
        "website": details.get("website", ""),
        "address": address,
        "pincode": _pincode_from_address(address),
        "maps_url": details.get("url", ""),
        "place_id": pid,
        "matched_query": query,
    }


def collect(api_key: str, areas: list[str] | None = None,
            terms: list[str] | None = None, verbose: bool = True) -> list[dict]:
    """Return raw candidate records (pre-dedupe) for the channel pipeline."""
    areas = areas or MUMBAI_AREAS
    terms = terms or SEARCH_TERMS

    seen_place_ids: set[str] = set()
    candidates: list[dict] = []

    for area in areas:
        for term in terms:
            query = f"{term} in {area}"
            if verbose:
                print(f"  searching: {query}")
            try:
                hits = _text_search(query, api_key)
            except RuntimeError as exc:
                print(f"    ! {exc}")
                continue
            for h in hits:
                pid = h.get("place_id")
                if not pid or pid in seen_place_ids:
                    continue
                seen_place_ids.add(pid)
                details = _place_details(pid, api_key)
                address = details.get("formatted_address", h.get("formatted_address", ""))
                candidates.append({
                    "name": details.get("name", h.get("name", "")),
                    "phone": details.get("formatted_phone_number", ""),
                    "phone_intl": details.get("international_phone_number", ""),
                    "website": details.get("website", ""),
                    "address": address,
                    "pincode": _pincode_from_address(address),
                    "area": area,
                    "category": term,
                    "rating": details.get("rating", ""),
                    "reviews": details.get("user_ratings_total", ""),
                    "maps_url": details.get("url", ""),
                    "place_id": pid,
                    "source": "google_places",
                    # Raw review objects (Google's up-to-5 "most relevant"),
                    # used by review_names.py to guess an owner/contact name.
                    # Dropped automatically before CSV write — not a real column.
                    "review_texts_raw": details.get("reviews", []),
                })
    if verbose:
        print(f"  collected {len(candidates)} unique places (before dedupe vs your list)")
    return candidates
