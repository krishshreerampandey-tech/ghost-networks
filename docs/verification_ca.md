# Verification of a random sample of address mismatches (CA)

100 mismatches drawn at random (half behavioral health, half other), checked against
independent web sources. Sites that copy NPPES verbatim were not counted as evidence.

| verdict | n |
|---|---|
| unresolved | 27 |
| nppes_wrong | 27 |
| both_plausible | 26 |
| medicare_wrong | 7 |
| telehealth_platform | 7 |
| neither_moved | 4 |
| false_positive_missing | 1 |
| false_positive_parser | 1 |

- Resolved cases: 73 of 100 (27 unresolved, excluded)
- **Real directory error among resolved mismatches: 38/73 = 52% (95% CI 41%–63%)**
- **When exactly one source was wrong, it was NPPES: 27/34 = 79% (95% CI 63%–90%)**
- Telehealth-platform addresses: 7 cases, 7 of them behavioral health

Caveat: unresolved cases skew toward solo behavioral health practitioners, who are
harder to find online, so the error rate for BH is the least certain number here.
