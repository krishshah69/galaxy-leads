"""
Self-test for the dedupe engine — proves the 'no duplicates' guarantee.
Run:  python test_dedupe.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from src.dedupe import (filter_new, is_duplicate, load_existing_keys,
                        normalize_name, normalize_phone)

existing = load_existing_keys("data/existing_contacts.csv")

# Candidates that SHOULD be caught as duplicates of the sample existing list.
should_be_dupes = [
    {"name": "Kumar Interiors", "phone": "098200 12345", "pincode": "400050"},      # same phone, name variant
    {"name": "Shreeji Architects and Associates", "phone": "", "pincode": "400058"},  # same name+pincode
    {"name": "Something Else", "phone": "", "pincode": "400076",
     "place_id": "ChIJexampleplaceid123"},                                          # same place_id
    {"name": "Elegant Home Designs Studio", "phone": "+919820098200", "pincode": "400076"},  # same phone
]

# Candidates that SHOULD pass through as new.
should_be_new = [
    {"name": "Nova Interiors", "phone": "9000011111", "pincode": "400001"},
    {"name": "Kumar Interiors", "phone": "9111122222", "pincode": "400099"},  # same name, DIFFERENT area+phone
]

print("Normalization checks:")
print("  ", normalize_name("Kumar Interiors Pvt Ltd"), "==", normalize_name("kumar interiors"))
print("  ", normalize_phone("+91 98200 12345"), "==", normalize_phone("098200-12345"))
assert normalize_name("Kumar Interiors Pvt Ltd") == normalize_name("kumar interiors")
assert normalize_phone("+91 98200 12345") == normalize_phone("098200-12345") == "9820012345"

print("\nDuplicate detection:")
for c in should_be_dupes:
    dup = is_duplicate(c, existing)
    print(f"  {'DUP ' if dup else 'MISS'}  {c['name']}")
    assert dup, f"Expected duplicate but passed: {c}"

for c in should_be_new:
    dup = is_duplicate(c, existing)
    print(f"  {'DUP ' if dup else 'NEW '}  {c['name']}")
    assert not dup, f"Expected new but flagged dupe: {c}"

print("\nEnd-to-end filter_new (also kills intra-batch dupes):")
batch = should_be_dupes + should_be_new + [should_be_new[0]]  # last one repeats Nova
fresh = filter_new(batch, existing)
print(f"  in: {len(batch)}  ->  new out: {len(fresh)}  (expected 2)")
assert len(fresh) == 2, fresh

print("\nALL TESTS PASSED - Duplicates are correctly filtered.")
