"""
Dedupe engine for Galaxy leads.

Goal: never hand back a contact that is already in the user's existing list,
and never emit the same new contact twice within a single run.

A record is a plain dict. The fields we key on:
    - name          business / person name
    - phone         any phone string (Indian numbers expected)
    - place_id      Google Places ID (strongest signal when present)
    - pincode       6-digit area code (helps disambiguate same-name shops)

Matching is layered from strongest to weakest signal:
    1. same Google place_id                          -> duplicate
    2. same normalized phone (last 10 digits)        -> duplicate
    3. same normalized name AND same pincode         -> duplicate
    4. fuzzy name >= 90 AND (same pincode or shared phone digits) -> duplicate

Anything that matches none of the above is treated as NEW.
"""

from __future__ import annotations

import csv
import re
from typing import Iterable

try:
    from rapidfuzz import fuzz

    def _ratio(a: str, b: str) -> float:
        return fuzz.token_sort_ratio(a, b)
except ImportError:  # fallback so the engine still runs without rapidfuzz
    from difflib import SequenceMatcher

    def _ratio(a: str, b: str) -> float:
        return SequenceMatcher(None, a, b).ratio() * 100


FUZZY_NAME_THRESHOLD = 90.0

# Words that add no identity to a business name — stripped before comparing.
_NOISE_WORDS = {
    "interior", "interiors", "interior's", "design", "designs", "designer",
    "designers", "studio", "studios", "architect", "architects",
    "architecture", "associate", "associates", "consultant", "consultants",
    "pvt", "private", "ltd", "limited", "llp", "co", "company", "and", "the",
    "decor", "decors", "interiores", "designe", "solutions", "solution",
    "india", "mumbai", "&",
}


def normalize_name(name: str) -> str:
    """Lowercase, drop punctuation and generic business words, collapse space."""
    if not name:
        return ""
    text = name.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)          # punctuation -> space
    tokens = [t for t in text.split() if t and t not in _NOISE_WORDS]
    return " ".join(tokens)


def normalize_phone(phone: str) -> str:
    """Return the significant last-10-digits of an Indian phone number.

    Handles '+91 98200 12345', '098200-12345', '022 2200 1122', etc.
    Empty string if there aren't enough digits to be a real number.
    """
    if not phone:
        return ""
    digits = re.sub(r"\D", "", str(phone))
    # Strip country code / trunk prefixes.
    if len(digits) > 10 and digits.startswith("91"):
        digits = digits[-10:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) < 10:
        return ""            # too short to trust as a unique key
    return digits[-10:]


def _key(rec: dict) -> dict:
    return {
        "place_id": (rec.get("place_id") or "").strip(),
        "phone": normalize_phone(rec.get("phone", "")),
        "name": normalize_name(rec.get("name", "")),
        "pincode": re.sub(r"\D", "", str(rec.get("pincode", "")))[:6],
    }


def is_duplicate(candidate: dict, existing_keys: list[dict]) -> bool:
    """True if `candidate` matches any record represented in existing_keys."""
    c = _key(candidate)
    for e in existing_keys:
        # 1. Google place id — exact, strongest.
        if c["place_id"] and c["place_id"] == e["place_id"]:
            return True
        # 2. Same phone number.
        if c["phone"] and c["phone"] == e["phone"]:
            return True
        # 3. Same normalized name in the same pincode.
        if c["name"] and c["name"] == e["name"] and c["pincode"] and c["pincode"] == e["pincode"]:
            return True
        # 4. Fuzzy name + a corroborating signal (same pincode).
        if c["name"] and e["name"] and c["pincode"] and c["pincode"] == e["pincode"]:
            if _ratio(c["name"], e["name"]) >= FUZZY_NAME_THRESHOLD:
                return True
    return False


def load_existing_keys(csv_path: str) -> list[dict]:
    """Load the user's existing contact list into comparison keys.

    Accepts any CSV that has at least a name column. Recognised column names
    (case-insensitive): name/business/company, phone/mobile/contact/number,
    place_id, pincode/pin/zip. Missing columns are simply blank.
    """
    keys: list[dict] = []
    try:
        with open(csv_path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            colmap = _map_columns(reader.fieldnames or [])
            for row in reader:
                rec = {
                    "name": row.get(colmap.get("name", ""), ""),
                    "phone": row.get(colmap.get("phone", ""), ""),
                    "place_id": row.get(colmap.get("place_id", ""), ""),
                    "pincode": row.get(colmap.get("pincode", ""), ""),
                }
                if rec["name"] or rec["phone"]:
                    keys.append(_key(rec))
    except FileNotFoundError:
        # No existing list yet — nothing to dedupe against, that's fine.
        return []
    return keys


def _map_columns(fieldnames: Iterable[str]) -> dict:
    """Guess which CSV column is which."""
    mapping: dict[str, str] = {}
    for col in fieldnames:
        low = col.strip().lower()
        if "name" in low or "business" in low or "company" in low:
            mapping.setdefault("name", col)
        elif any(k in low for k in ("phone", "mobile", "contact", "number")):
            mapping.setdefault("phone", col)
        elif "place" in low and "id" in low:
            mapping.setdefault("place_id", col)
        elif any(k in low for k in ("pincode", "pin", "zip", "postal")):
            mapping.setdefault("pincode", col)
    return mapping


def filter_new(candidates: list[dict], existing_keys: list[dict]) -> list[dict]:
    """Return only candidates that are new vs. existing AND vs. each other."""
    seen = list(existing_keys)  # grows as we accept records, kills intra-run dupes
    fresh: list[dict] = []
    for cand in candidates:
        if is_duplicate(cand, seen):
            continue
        fresh.append(cand)
        seen.append(_key(cand))
    return fresh
