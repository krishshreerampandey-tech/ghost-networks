from ghost_networks.normalize import (
    address_similarity,
    is_behavioral_health,
    normalize_address,
    normalize_phone,
)


def test_abbreviations_make_equivalent_addresses_identical():
    a = normalize_address("123 North Main Street", "Suite 4")
    b = normalize_address("123 N. MAIN ST.", "STE 4")
    assert a == b == "123 N MAIN ST STE 4"


def test_missing_suite_still_scores_high():
    a = normalize_address("500 State St", "Ste 210")
    b = normalize_address("500 State Street")
    assert address_similarity(a, b) >= 90


def test_different_house_number_is_a_different_building():
    a = normalize_address("500 State St")
    b = normalize_address("501 State St")
    assert address_similarity(a, b) <= 50


def test_completely_different_addresses_score_low():
    a = normalize_address("2400 Wilshire Blvd")
    b = normalize_address("88 Ocean Ave")
    assert address_similarity(a, b) < 50


def test_directional_glued_to_house_number():
    # Real case from the verification pilot: flagged as a mismatch before this fix.
    a = normalize_address("210S GRAND AVE 407")
    b = normalize_address("210 S GRAND AVE")
    assert a.startswith("210 S GRAND AVE")
    assert address_similarity(a, b) >= 85


def test_phone_normalization():
    assert normalize_phone("(805) 555-0142") == "8055550142"
    assert normalize_phone("1-805-555-0142") == "8055550142"
    assert normalize_phone("8055550142.0") == ""  # floats from bad CSV parsing are rejected
    assert normalize_phone("555-0142") == ""
    assert normalize_phone(None) == ""


def test_behavioral_health_taxonomy():
    assert is_behavioral_health("2084P0800X")  # psychiatry
    assert is_behavioral_health("1041C0700X")  # clinical social worker
    assert not is_behavioral_health("207Q00000X")  # family medicine
    assert not is_behavioral_health(None)
