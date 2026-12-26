# Ghost Networks

**[▶ Live dashboard](https://ghost-networks-ca.streamlit.app/)**

**How often do California's government provider directories disagree about where a clinician practices, and which one is wrong?**

"Ghost networks" are provider directories full of clinicians who have moved, retired, or never answer. They're best documented in mental health care, where a patient in crisis calls a number that no longer works. Insurer directories are built partly from two government sources: the national **NPI Registry (NPPES)** and **Medicare's provider directory**. This project measures how often those two sources disagree for every California clinician, tests why, and web-verifies a random sample to find out which source is wrong.

## Key findings (California, December 2026 data)

| | |
|---|---|
| Clinicians compared (in both directories) | **145,924** |
| Address disagrees: behavioral health vs. everyone else | **59% vs 48%** |
| Behavioral-health effect after controlling for telehealth, solo practice, record age, # of sites, region | **+12.9 pts** (95% CI 12.1–13.6) |
| Web-verified disagreements that were real errors (weighted) | **52%** (95% CI 38–65%; 73 resolved of 100) |
| When exactly one source was wrong, it was the NPI Registry (weighted) | **83%** (95% CI 69–96%) |

- **Counselors (73%) and marriage & family therapists (64%)** mismatch most. Both could first bill Medicare only in January 2024, so their Medicare records are new while their NPI records may be years old (a hypothesis, not tested).
- **Telehealth doesn't explain the gap.** Clinicians whose Medicare record lists telehealth are actually *less* likely to mismatch (odds ratio 0.60), and the behavioral-health gap survives controlling for it.
- **Medicare lists telehealth company headquarters as practice locations.** Seven sampled therapists were listed at the same out-of-state billing addresses (Miami, North Carolina, Silicon Valley). This is a narrower pattern than Medicare's telehealth flag captures.
- **Some clinicians are still listed where they trained.** The training-address hypothesis is mostly *rejected* overall (teaching-hospital addresses are more accurate, since most people listed there are current faculty), but an old record costs twice as much there, and residency-heavy county hospitals are hotspots (**Harbor-UCLA: 91%**).

## Method in one paragraph

Both sources are cleaned with the same rules (USPS abbreviations, punctuation, directionals) and compared with a 0–100 token-set similarity score; a different house number caps the score at 50. A clinician only counts as a mismatch if **none** of their NPI addresses (primary + secondary) match **any** of their Medicare locations. Scores are bimodal, so the result barely moves for any cutoff between 70 and 95. A logistic regression (robust SEs, ZIP3 fixed effects) tests whether the behavioral-health gap survives confounders. A stratified random sample of 100 mismatches (50 behavioral health, 50 other) was web-verified against search results and employer pages, with AI-assisted lookups under fixed rules; ambiguous cases were left unresolved rather than guessed. Because behavioral health is only 16% of mismatches but half the sample, statewide rates are reweighted (stratified estimator). The real-error rate is about the same in both groups (53% vs 51%). Every choice and the reason for it is in [`docs/decisions/README.md`](docs/decisions/README.md).

## Dashboard

**Live: https://ghost-networks-ca.streamlit.app/**

A Streamlit app (`app/`) tells the story and lets you explore by county. It reads only aggregate tables. No individual provider is shown, and groups under 30 clinicians are suppressed.

```bash
uv run streamlit run app/streamlit_app.py
```

## Reproduce

Requires [uv](https://docs.astral.sh/uv/) and ~15GB of disk space.

```bash
# 1. Download public data into data/raw/ (see "Data sources")
# 2. Run the pipeline
uv run python -m ghost_networks.ingest --state CA        # 11GB NPPES -> 1.2M CA rows (~10s, DuckDB)
uv run python -m ghost_networks.compare --state CA       # NPPES vs Medicare, per-provider flags
uv run python -m ghost_networks.training --state CA      # teaching-hospital address flag
uv run python -m ghost_networks.model --state CA         # logistic regression
uv run python -m ghost_networks.verification             # verified-sample summary
uv run python -m ghost_networks.aggregates --state CA    # tables for the app
uv run pytest                                            # address-cleaning tests
```

## Data sources (all public)

- [CMS NPPES NPI Registry](https://download.cms.gov/nppes/NPI_Files.html), full monthly file (Dec 2026)
- [CMS Doctors & Clinicians National Downloadable File](https://data.cms.gov/provider-data/dataset/mj5m-pzi6) (Dec 2026)
- [CMS Open Payments teaching hospital list](https://www.cms.gov/priorities/key-initiatives/open-payments/resources/reporting-entitities)
- [2020 Census ZCTA–county relationship file](https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.html)

## Repo layout

```
src/ghost_networks/   pipeline (ingest, normalize, compare, training, model, verification, aggregates)
tests/                unit tests for the address/phone cleaning rules
app/                  Streamlit dashboard + aggregate data it reads
data/verification/    the web-verified sample: provider type, credential, verdict (names/evidence kept private)
docs/                 decision log, model and verification reports
```

## Limitations

- A mismatch means the sources disagree, not that either is wrong; about half are clinicians working across several sites of one health system. That's why the error figure comes from the verified sample.
- Unresolved verification cases skew toward solo behavioral-health clinicians, who are harder to find online, so the behavioral-health error rate is the least certain number.
- Only clinicians who bill Medicare can be compared. Next phase: insurer FHIR provider directories.
