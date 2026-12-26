# Decision log

Every fork in the road gets a short note here: what we chose, what we didn't, and why.
Read these before an interview — they are the answers to "why did you do it that way?"

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Language | Python + DuckDB SQL | Most common analyst stack; DuckDB queries a 10GB CSV on a laptop without loading it into memory. |
| 2 | Deliverable | Streamlit dashboard + README write-up | Recruiters can click a live link in 10 seconds; the write-up carries the findings. |
| 3 | Scope | California pilot, then national | Get the full pipeline working end-to-end on a smaller slice before scaling. CA also has a directory-accuracy law (SB 137) for a policy hook. |
| 4 | Data in git | Never commit raw data | Files are huge and public; scripts re-download them, which makes the project reproducible. |
| 5 | Comparison source (v1) | CMS Doctors & Clinicians National Downloadable File | Medicare's own provider directory (powers Care Compare). Same NPI key as NPPES, so the join is exact; disagreements are about the *data*, not the matching. |
| 6 | What counts as a mismatch | Address, phone, specialty | These are the three things a patient uses to find and reach a provider. "Missing from Medicare" was excluded: many providers simply don't bill Medicare, so it's not evidence of a ghost. |
| 7 | Insurer directories | Phase 2 | Payer FHIR APIs are the real battleground but inconsistent; ship the government-source core first. |
| 8 | Headline angle | Behavioral health spotlight | Ghost networks are best documented and most harmful in mental health (patients in crisis calling dead numbers). All of CA is analyzed; BH is the story. |
| 9 | Address matching | Normalize + fuzzy similarity with a tested threshold | Exact match overcounts (typos look like ghosts); geocoding 1M rows is slow. Fuzzy scoring plus a sensitivity chart shows the result doesn't hinge on one arbitrary cutoff. |
| 10 | Multiple locations | Best match across ALL locations on both sides | Medicare lists one row per practice site and NPPES has a secondary-locations file. A field is a mismatch only if it matches *none* of the provider's locations. Adding NPPES secondary locations (125,765 rows) lowered the BH mismatch rate from 62.7% to 59.8%, so it mattered. |
| 11 | Threshold = 85 | Robust | Address scores are bimodal (true matches ~100, true mismatches 20-50, almost nothing 60-80). Moving the cutoff from 70 to 95 changes the BH rate by <2 points. |
| 12 | Phone mismatch | Secondary metric, with caveat | ~63% disagree for everyone; Medicare often lists a group's main line while NPPES lists a direct line, so phone is noisier than address. |
| 13 | Model | Logistic regression, robust SEs, ZIP3 fixed effects | Binary outcome; odds ratios plus an average marginal effect in percentage points (readable by non-statisticians). Controls for telehealth and solo practice because BH providers are much more often both (39% vs 26% telehealth; 39% vs 13% solo). Small ZIP3 regions (<300 clinicians) pooled after a convergence warning; the result didn't change. |
| 14 | Ground truth | Web-verify a 100-provider random sample (20 pilot + 80 batch), Wilson CIs | Says which source is actually wrong. Sites that copy NPPES (dr-leonardo, NPI lookups) are excluded as evidence; ambiguous cases are "unresolved", not guessed. ~180 Firecrawl credits. |
| 15 | Blank addresses | Unjudgeable, not mismatches | The batch surfaced a provider flagged only because Medicare had no address. 675 such cases now excluded; BH gap moved 11.5 -> 11.1 pts. |
| 16 | Training-address hypothesis | Tested against CMS teaching hospital list | Mostly rejected overall (teaching-hospital addresses mismatch *less*: current faculty). But the staleness penalty is 2x larger there (+11.4 vs +5.2 pts), and residency-heavy county hospitals (Harbor-UCLA 91%) are hotspots, with clinicians reappearing at nearby Kaiser sites. |
| 17 | Dashboard privacy | Aggregates only; groups <30 suppressed | Half of mismatches aren't errors (multi-site), so flagging named individuals would be unfair. The app ships no provider-level rows. |
| 18 | Dashboard design | Story tab + county explorer, data-journalism style | Validated colorblind-safe pair (blue = everyone else, orange = behavioral health); orange is low-contrast on white, so every chart is direct-labeled and backed by a table. Mercator projection with gray for suppressed counties. |
