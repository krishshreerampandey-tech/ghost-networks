"""Does behavioral health predict an address mismatch after accounting for confounders?

Raw gap: BH clinicians' addresses disagree ~11 points more often. But BH providers are
also far more often solo and telehealth, both plausible causes of address churn. A
logistic regression asks whether BH still matters holding those (and record age,
number of sites, and region) fixed.

Usage:  uv run python -m ghost_networks.model --state CA
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import numpy as np
import polars as pl
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed"
DOCS = ROOT / "docs"

SNAPSHOT = date(2026, 12, 13)  # NPPES file date


def build_frame(state: str) -> pl.DataFrame:
    df = pl.read_parquet(OUT / f"comparison_{state.lower()}.parquet").filter(pl.col("in_medicare"))
    return df.with_columns(
        pl.col("address_mismatch").cast(pl.Int8).alias("mismatch"),
        pl.col("is_bh").cast(pl.Int8).alias("bh"),
        pl.col("offers_telehealth").cast(pl.Int8).alias("telehealth"),
        (pl.col("max_group_size").fill_null(0) <= 1).cast(pl.Int8).alias("solo"),
        ((pl.lit(SNAPSHOT) - pl.col("last_update_date")).dt.total_days() / 365.25).alias("yrs_since_update"),
        ((pl.lit(SNAPSHOT) - pl.col("enumeration_date")).dt.total_days() / 365.25).alias("yrs_since_npi"),
        pl.col("n_medicare_locations").clip(upper_bound=10).alias("n_sites"),
        # 3-digit ZIP prefix = USPS sectional center, a coarse geographic region (~70 in CA).
        pl.col("zip5").str.slice(0, 3).alias("zip3"),
    ).drop_nulls(["mismatch", "yrs_since_update", "yrs_since_npi", "zip3"]).with_columns(
        # Regions with <300 clinicians give unstable fixed effects (and broke convergence); pool them.
        pl.when(pl.len().over("zip3") >= 300).then(pl.col("zip3")).otherwise(pl.lit("other")).alias("zip3")
    )


def fit(state: str) -> None:
    df = build_frame(state).to_pandas()
    raw = df.groupby("bh")["mismatch"].mean()

    formula = "mismatch ~ bh + telehealth + solo + yrs_since_update + yrs_since_npi + n_sites + C(zip3)"
    model = smf.logit(formula, data=df).fit(disp=False, cov_type="HC1", maxiter=200)
    assert model.mle_retvals["converged"], "model did not converge"

    terms = ["bh", "telehealth", "solo", "yrs_since_update", "yrs_since_npi", "n_sites"]
    ci = model.conf_int().loc[terms]
    table = pl.DataFrame({
        "term": terms,
        "odds_ratio": np.exp(model.params[terms]).round(3).tolist(),
        "or_95ci_low": np.exp(ci[0]).round(3).tolist(),
        "or_95ci_high": np.exp(ci[1]).round(3).tolist(),
        "p_value": model.pvalues[terms].map(lambda p: float(f"{p:.2g}")).tolist(),
    })

    # Average marginal effect of BH: percentage-point change in P(mismatch), the
    # number a non-statistician can read.
    me = model.get_margeff(at="overall", dummy=True).summary_frame().loc["bh"]

    lines = [
        f"# Mismatch model ({state.upper()})",
        "",
        f"n = {int(model.nobs):,} clinicians in both NPPES and Medicare. Logistic regression, robust (HC1) SEs, ZIP3 fixed effects.",
        "",
        f"- Raw address-mismatch rate: BH {raw[1]:.1%} vs other {raw[0]:.1%} (gap {raw[1]-raw[0]:+.1%})",
        f"- **Adjusted BH effect: {me['dy/dx']:+.1%} points** (95% CI {me['Conf. Int. Low']:+.1%} to {me['Cont. Int. Hi.']:+.1%})",
        f"- Pseudo R²: {model.prsquared:.3f}",
        "",
        "| term | odds ratio | 95% CI | p |",
        "|---|---|---|---|",
        *[f"| {r['term']} | {r['odds_ratio']} | {r['or_95ci_low']}–{r['or_95ci_high']} | {r['p_value']} |" for r in table.iter_rows(named=True)],
    ]
    report = "\n".join(lines)
    table.write_csv(ROOT / "data" / "processed" / f"model_terms_{state.lower()}.csv")
    (ROOT / "data" / "processed" / f"model_effect_{state.lower()}.json").write_text(
        __import__("json").dumps({
            "bh_ame": float(me["dy/dx"]), "bh_ame_lo": float(me["Conf. Int. Low"]),
            "bh_ame_hi": float(me["Cont. Int. Hi."]), "n": int(model.nobs), "pseudo_r2": float(model.prsquared),
        })
    )
    DOCS.mkdir(exist_ok=True)
    (DOCS / f"model_{state.lower()}.md").write_text(report + "\n")
    print(report)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="CA")
    fit(ap.parse_args().state)
