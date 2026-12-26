"""Summarize the hand-verified random sample of address mismatches.

Each sampled mismatch got one verdict from web evidence (see data/verification/):
  nppes_wrong / medicare_wrong / neither_moved      -> a real directory error
  both_plausible / false_positive_*                 -> not an error (multi-site, or our bug)
  telehealth_platform                               -> Medicare lists an online platform's HQ
  unresolved                                        -> not enough evidence; excluded from rates

Usage:  uv run python -m ghost_networks.verification
"""

from __future__ import annotations

from math import sqrt
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data" / "verification" / "verified_100_anonymized.csv"  # names/NPIs/addresses kept in private/
DOCS = ROOT / "docs"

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


def summarize() -> str:
    df = pl.read_csv(SAMPLE)
    v = df["verdict"].to_list()
    n_total = len(v)
    resolved = [x for x in v if x != "unresolved"]
    errors = sum(x in REAL_ERROR for x in resolved)
    nppes, mcr = v.count("nppes_wrong"), v.count("medicare_wrong")
    tele = v.count("telehealth_platform")
    tele_bh = df.filter(pl.col("verdict") == "telehealth_platform")["grp"].eq("BH").sum()

    lines = [
        "# Verification of a random sample of address mismatches (CA)",
        "",
        f"{n_total} mismatches drawn at random (half behavioral health, half other), checked against",
        "independent web sources. Sites that copy NPPES verbatim were not counted as evidence.",
        "",
        "| verdict | n |",
        "|---|---|",
        *[f"| {r['verdict']} | {r['n']} |" for r in df.group_by("verdict").len("n").sort("n", descending=True).iter_rows(named=True)],
        "",
        f"- Resolved cases: {len(resolved)} of {n_total} ({v.count('unresolved')} unresolved, excluded)",
        f"- **Real directory error among resolved mismatches: {fmt(errors, len(resolved))}**",
        f"- **When exactly one source was wrong, it was NPPES: {fmt(nppes, nppes + mcr)}**",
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
