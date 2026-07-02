"""
Guess an owner/contact person's name from a business's Google reviews.

Why: cold outreach that says "Hi Rahul" instead of "Dear Sir/Madam" converts
far better — this is exactly what Galaxy wants for credibility with designers.

Source: only Google's own Place Details "reviews" field — up to 5 reviews
Google itself marks "most relevant" for that place. This is the official API,
not scraping the Maps webpage for the full review list (which would violate
Google's ToS). If the business has no reviews, or none happen to name anyone,
this correctly returns nothing rather than guessing.

IMPORTANT — this is a heuristic, not a fact:
    - It pattern-matches capitalized names near phrases like "Thanks Rahul" or
      "Ar. Priya Shah was great". It can miss real names, and can occasionally
      grab a happy CLIENT's name instead of the owner's (a review might thank
      the client's own contractor, not the studio's designer).
    - Every candidate comes with the review snippet it was found in
      (`owner_name_evidence`) specifically so a human can sanity-check it
      before it goes into an email — don't auto-send without a quick glance.
    - Confidence (`owner_name_hits`) is just how many separate reviews
      mentioned that same name; 1 hit is a guess, 2+ hits is a real signal.
"""

from __future__ import annotations

import re

# Words that are capitalized but are never a person's name — filters false
# positives out of the regex matches below.
_STOPWORDS = {
    "the", "team", "staff", "everyone", "everybody", "all", "guys", "google",
    "mumbai", "india", "interior", "interiors", "design", "designs", "studio",
    "architects", "architecture", "this", "place", "company", "firm",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
}

_NAME = r"([A-Z][a-zA-Z'\-]{1,20}(?:\s+[A-Z][a-zA-Z'\-]{1,20}){0,2})"

# (regex, description) — each must contain exactly one capturing group: the name.
# Trigger words use the (?i:...) scoped-insensitive group so "Thanks"/"thanks"
# both match, WITHOUT making _NAME's [A-Z] insensitive too (a plain re.I flag
# on the whole pattern would let it match lowercase words like "for" as a
# "name" — scoping the flag to just the trigger avoids that).
_PATTERNS = [
    (re.compile(rf"\b(?:Mr|Mrs|Ms|Miss|Dr|Ar|Er)\.?\s+{_NAME}"), "honorific"),
    (re.compile(rf"\b(?i:thanks?)\s+(?:(?i:to)\s+)?{_NAME}\b"), "thanks"),
    (re.compile(rf"\b(?i:thank\s+you)\s+(?:(?i:so\s+much)\s+)?(?:(?i:to)\s+)?{_NAME}\b"), "thank you"),
    (re.compile(rf"\b(?i:ask\s+for)\s+{_NAME}\b"), "ask for"),
    (re.compile(rf"\b(?i:spoke\s+(?:to|with))\s+{_NAME}\b"), "spoke with"),
    (re.compile(rf"\b(?i:worked\s+with)\s+{_NAME}\b"), "worked with"),
    (re.compile(rf"\b(?i:met)\s+{_NAME}\b"), "met"),
    (re.compile(rf"\b(?i:shoutout|kudos|special\s+mention)\s+(?i:to)\s+{_NAME}\b"), "shoutout"),
    (re.compile(rf"\b(?i:highly\s+recommend)\s+{_NAME}\b"), "recommend"),
    (re.compile(
        rf"\b{_NAME}\s+(?i:was|is)\s+(?:(?i:very|extremely)\s+)?"
        r"(?i:helpful|professional|responsive|patient|amazing|great|wonderful|"
        r"excellent|knowledgeable|talented|creative|courteous)\b"
    ), "praised"),
]


def _clean_candidate(raw: str, business_name: str) -> str | None:
    tokens = raw.split()
    if not tokens:
        return None
    if any(t.lower() in _STOPWORDS for t in tokens):
        return None
    if raw.strip().lower() in business_name.lower():
        return None  # matched the business's own name, not a person
    return raw.strip()


def extract_owner_candidate(reviews: list[dict], business_name: str = "") -> dict:
    """Return the best-guess owner/contact name found across `reviews`.

    reviews: Google Place Details "reviews" list (each has a "text" field).
    Returns {} fields all blank if nothing was found — never fabricates a name.
    """
    counts: dict[str, int] = {}
    display_name: dict[str, str] = {}
    first_evidence: dict[str, str] = {}
    first_label: dict[str, str] = {}

    for review in reviews or []:
        text = (review or {}).get("text", "") or ""
        if not text:
            continue
        for pattern, label in _PATTERNS:
            for m in pattern.finditer(text):
                candidate = _clean_candidate(m.group(1), business_name)
                if not candidate:
                    continue
                key = candidate.lower()
                counts[key] = counts.get(key, 0) + 1
                display_name.setdefault(key, candidate)
                first_label.setdefault(key, label)
                if key not in first_evidence:
                    start = max(0, m.start() - 40)
                    end = min(len(text), m.end() + 40)
                    snippet = text[start:end].replace("\n", " ").strip()
                    first_evidence[key] = f"...{snippet}..."

    if not counts:
        return {"owner_name_candidate": "", "owner_name_hits": 0,
                "owner_name_evidence": "", "owner_name_match_type": ""}

    counts = _merge_name_variants(counts)

    best_key = max(counts, key=lambda k: counts[k])
    return {
        "owner_name_candidate": display_name[best_key],
        "owner_name_hits": counts[best_key],
        "owner_name_evidence": first_evidence[best_key],
        "owner_name_match_type": first_label[best_key],
    }


def _merge_name_variants(counts: dict[str, int]) -> dict[str, int]:
    """Fold partial mentions ("Rahul") into the fullest name seen ("Rahul Mehta").

    Reviews rarely use a person's full name every time. Without this, "Rahul",
    "Rahul Mehta" and "Ar. Rahul Mehta" would each look like a separate,
    low-confidence candidate instead of one strong one.
    """
    by_length = sorted(counts, key=lambda k: -len(k.split()))
    merged: dict[str, int] = {}
    absorbed: set[str] = set()
    for longer in by_length:
        if longer in absorbed:
            continue
        longer_tokens = set(longer.split())
        total = counts[longer]
        for shorter in by_length:
            if shorter == longer or shorter in absorbed:
                continue
            shorter_tokens = shorter.split()
            if len(shorter_tokens) < len(longer_tokens) and set(shorter_tokens) <= longer_tokens:
                total += counts[shorter]
                absorbed.add(shorter)
        merged[longer] = total
    return merged
