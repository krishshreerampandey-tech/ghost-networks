# Verification of a random sample of address mismatches (CA)

100 mismatches: 50 behavioral health and 50 other, each drawn at random within its group,
checked against independent web sources (search results and employer/clinic pages). Sites that
copy NPPES verbatim were not counted as evidence. Statewide rates are reweighted by each group's
share of all mismatches, since behavioral health was deliberately oversampled.

| verdict | n |
|---|---|
| nppes_wrong | 27 |
| unresolved | 27 |
| both_plausible | 26 |
| telehealth_platform | 7 |
| medicare_wrong | 7 |
| neither_moved | 4 |
| false_positive_parser | 1 |
| false_positive_missing | 1 |

- Resolved cases: 73 of 100 (27 unresolved, excluded)
- **Real directory error among resolved mismatches (weighted): 52% (95% CI 38%–65%)**
  - BH: 17/32 = 53% (95% CI 36%–69%)
  - other: 21/41 = 51% (95% CI 36%–66%)
- **When exactly one source was wrong, it was NPPES (weighted): 83% (95% CI 69%–96%)**
  - BH: 10/14 = 71% (95% CI 45%–88%)
  - other: 17/20 = 85% (95% CI 64%–95%)
- Unweighted, for reference: real error 38/73 = 52% (95% CI 41%–63%); NPPES 27/34 = 79% (95% CI 63%–90%)
- Weights (share of mismatches): BH 16.1%, other 83.9%
- Telehealth-platform addresses: 7 cases, 7 of them behavioral health

Caveat: unresolved cases skew toward solo behavioral health practitioners, who are
harder to find online, so the error rate for BH is the least certain number here.
