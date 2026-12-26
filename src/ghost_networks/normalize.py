"""Cleaning rules that make two sources comparable before we call anything a mismatch.

The core idea: a difference only counts as a "ghost" signal if it survives cleanup.
"123 Main St Ste 4" and "123 MAIN STREET SUITE 4" are the same place, so they must
not be counted against data quality. Every rule here is there to remove a false alarm.
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz

# USPS Publication 28 standard abbreviations (subset covering >95% of real usage).
_STREET_SUFFIX = {
    "STREET": "ST", "AVENUE": "AVE", "AV": "AVE", "BOULEVARD": "BLVD", "ROAD": "RD",
    "DRIVE": "DR", "LANE": "LN", "COURT": "CT", "PLACE": "PL", "PARKWAY": "PKWY",
    "HIGHWAY": "HWY", "CIRCLE": "CIR", "TERRACE": "TER", "SQUARE": "SQ", "TRAIL": "TRL",
    "WAY": "WAY", "PLAZA": "PLZ", "CENTER": "CTR", "CENTRE": "CTR",
}
_DIRECTIONAL = {
    "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W",
    "NORTHEAST": "NE", "NORTHWEST": "NW", "SOUTHEAST": "SE", "SOUTHWEST": "SW",
}
_UNIT = {
    "SUITE": "STE", "STE.": "STE", "APARTMENT": "APT", "BUILDING": "BLDG", "FLOOR": "FL",
    "ROOM": "RM", "UNIT": "UNIT", "#": "STE",
}
_TOKEN_MAP = {**_STREET_SUFFIX, **_DIRECTIONAL, **_UNIT}


def normalize_address(line1: str | None, line2: str | None = None) -> str:
    """Uppercase, strip punctuation, and apply USPS abbreviations to a street address."""
    text = " ".join(p for p in (line1, line2) if p)
    if not text:
        return ""
    text = text.upper().replace("#", " # ")
    text = re.sub(r"[.,]", " ", text)
    # "210S GRAND AVE" -> "210 S GRAND AVE": a directional glued onto the house number.
    text = re.sub(r"^(\d+)(N|S|E|W|NE|NW|SE|SW)\s", r"\1 \2 ", text.strip())
    tokens = [_TOKEN_MAP.get(t, t) for t in text.split()]
    return " ".join(tokens)


def street_number(addr: str) -> str:
    """Leading house number, e.g. '1234' from '1234 STATE ST STE 200'. Empty if none."""
    m = re.match(r"^(\d+[A-Z]?)\b", addr)
    return m.group(1) if m else ""


def address_similarity(a: str, b: str) -> float:
    """0-100 similarity between two *normalized* addresses.

    token_set_ratio ignores word order and extra tokens, so a missing suite number
    still scores high. A different house number is a different building, so we
    cap the score at 50 in that case: no amount of string similarity rescues it.
    """
    if not a or not b:
        return 0.0
    score = fuzz.token_set_ratio(a, b)
    na, nb = street_number(a), street_number(b)
    if na and nb and na != nb:
        score = min(score, 50.0)
    return float(score)


def normalize_phone(raw: str | None) -> str:
    """Return the 10-digit US number, or '' if it isn't one (drops +1 and formatting)."""
    if not raw:
        return ""
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits if len(digits) == 10 else ""


# Behavioral health = NUCC taxonomy codes for mental health and substance use providers.
BEHAVIORAL_HEALTH_PREFIXES = (
    "2084P08",     # psychiatry (adult, child, geriatric, forensic...)
    "2084A0401X",  # addiction medicine
    "103T",        # psychologists
    "1041C0700X",  # clinical social worker
    "101Y",        # counselors (mental health, addiction, professional)
    "106H",        # marriage & family therapist
    "363LP0808X",  # psychiatric / mental health nurse practitioner
    "364SP08",     # psychiatric clinical nurse specialist
)


def is_behavioral_health(taxonomy: str | None) -> bool:
    return bool(taxonomy) and taxonomy.startswith(BEHAVIORAL_HEALTH_PREFIXES)
