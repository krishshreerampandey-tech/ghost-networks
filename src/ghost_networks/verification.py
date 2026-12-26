"""Summarize the web-verified sample of address mismatches.

The sample is stratified: 50 behavioral-health and 50 other mismatches, drawn at random
within each group. Behavioral health is only ~16% of all mismatches, so statewide rates
are reweighted by each group's share of mismatches (stratified estimator, normal-approx CI).
Per-group rates use Wilson intervals.

Each sampled mismatch got one verdict from web evidence:
  nppes_wrong / medicare_wrong / neither_moved      -> a real directory error
  both_plausible / false_positive_*                 -> not an error (multi-site, or our bug)
  telehealth_platform                               -> Medicare lists an online platform's HQ
  unresolved                                        -> not enough evidence; excluded from rates

Usage:  uv run python -m ghost_networks.verification
"""

from __future__ import annotations

from math import sqrt
from pathlib import Path

import duckdb
import polars as pl

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data" / "verification" / "verified_100_anonymized.csv"  # names/NPIs/addresses kept in private/
DOCS = ROOT / "docs"
COMPARISON = ROOT / "data" / "processed" / "comparison_ca.parquet"
GROUPS = ("BH", "other")

REAL_ERROR = {"nppes_wrong", "medicare_wrong", "neither_moved"}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval: behaves well for small n and rates near 0 or 1."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return center - half, center + half


def fmt(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k/n:.0%} (95% CI {lo:.0%}–{hi:.0%})"


def mismatch_weights() -> dict[str, float]:
    """Each group's share of all judgeable address mismatches in the state."""
    rows = duckdb.sql(
        f"SELECT is_bh, count(*) n FROM '{COMPARISON}' WHERE address_mismatch GROUP BY 1"
    ).fetchall()
    n = {("BH" if bh else "other"): k for bh, k in rows}
    return {g: n[g] / sum(n.values()) for g in GROUPS}


def stratified(df: pl.DataFrame, num: pl.Expr, den: pl.Expr, w: dict[str, float]) -> dict:
    """Population-weighted rate of `num` among rows meeting `den`, plus per-group detail."""
    est = var = 0.0
    groups = {}
    for g in GROUPS:
        sub = df.filter((pl.col("grp") == g) & den)
        k, n = sub.filter(num).height, sub.height
        p = k / n
        est += w[g] * p
        var += w[g] ** 2 * p * (1 - p) / n
        groups[g] = {"k": k, "n": n, "rate": p, "ci": list(wilson(k, n))}
    se = sqrt(var)
    return {"rate": est, "ci": [max(0.0, est - 1.96 * se), min(1.0, est + 1.96 * se)], "groups": groups}


def estimates(df: pl.DataFrame | None = None) -> dict:
    df = pl.read_csv(SAMPLE) if df is None else df
    w = mismatch_weights()
    return {
        "weights": w,
        "real_error": stratified(df, pl.col("verdict").is_in(list(REAL_ERROR)), pl.col("verdict") != "unresolved", w),
        "nppes_share": stratified(
            df, pl.col("verdict") == "nppes_wrong", pl.col("verdict").is_in(["nppes_wrong", "medicare_wrong"]), w
        ),
    }


def pct_ci(x: dict) -> str:
    return f"{x['rate']:.0%} (95% CI {x['ci'][0]:.0%}–{x['ci'][1]:.0%})"


def summarize() -> str:
    df = pl.read_csv(SAMPLE)
    v = df["verdict"].to_list()
    n_total = len(v)
    resolved = [x for x in v if x != "unresolved"]
    errors = sum(x in REAL_ERROR for x in resolved)
    nppes, mcr = v.count("nppes_wrong"), v.count("medicare_wrong")
    tele = v.count("telehealth_platform")
    est = estimates(df)
    tele_bh = df.filter(pl.col("verdict") == "telehealth_platform")["grp"].eq("BH").sum()

    lines = [
        "# Verification of a random sample of address mismatches (CA)",
        "",
        f"{n_total} mismatches: 50 behavioral health and 50 other, each drawn at random within its group,",
        "checked against independent web sources (search results and employer/clinic pages). Sites that",
        "copy NPPES verbatim were not counted as evidence. Statewide rates are reweighted by each group's",
        "share of all mismatches, since behavioral health was deliberately oversampled.",
        "",
        "| verdict | n |",
        "|---|---|",
        *[f"| {r['verdict']} | {r['n']} |" for r in df.group_by("verdict").len("n").sort("n", descending=True).iter_rows(named=True)],
        "",
        f"- Resolved cases: {len(resolved)} of {n_total} ({v.count('unresolved')} unresolved, excluded)",
        f"- **Real directory error among resolved mismatches (weighted): {pct_ci(est['real_error'])}**",
        *[f"  - {g}: {fmt(x['k'], x['n'])}" for g, x in est["real_error"]["groups"].items()],
        f"- **When exactly one source was wrong, it was NPPES (weighted): {pct_ci(est['nppes_share'])}**",
        *[f"  - {g}: {fmt(x['k'], x['n'])}" for g, x in est["nppes_share"]["groups"].items()],
        f"- Unweighted, for reference: real error {fmt(errors, len(resolved))}; NPPES {fmt(nppes, nppes + mcr)}",
        f"- Weights (share of mismatches): BH {est['weights']['BH']:.1%}, other {est['weights']['other']:.1%}",
        f"- Telehealth-platform addresses: {tele} cases, {tele_bh} of them behavioral health",
        "",
        "Caveat: unresolved cases skew toward solo behavioral health practitioners, who are",
        "harder to find online, so the error rate for BH is the least certain number here.",
    ]
    report = "\n".join(lines)
    (DOCS / "verification_ca.md").write_text(report + "\n")
    return report


if __name__ == "__main__":
    print(summarize())
