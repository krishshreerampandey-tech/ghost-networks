"""Build the small, aggregate-only tables the Streamlit app reads.

The app is deployed without the 11GB raw data, so everything it shows is computed
here and saved under app/data/. No row in these files describes an individual
provider, and any group under MIN_CELL clinicians is suppressed.

Usage:  uv run python -m ghost_networks.aggregates --state CA
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import polars as pl

from ghost_networks import model as model_mod
from ghost_networks import verification as ver_mod

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
APP = ROOT / "app" / "data"

MIN_CELL = 30  # suppress any group smaller than this

BH_TYPES = {  # NUCC taxonomy prefix -> readable label (first match wins)
    "2084P08": "Psychiatrist", "2084A0401X": "Addiction medicine", "103T": "Psychologist",
    "1041C0700X": "Clinical social worker", "101Y": "Counselor", "106H": "Marriage & family therapist",
    "363LP0808X": "Psychiatric nurse practitioner", "364SP08": "Psychiatric nurse specialist",
}


def clean_hospital_name(name: str) -> str:
    """Fix title-casing artifacts in the CMS list ('Harbor-Ucla' -> 'Harbor-UCLA')."""
    fixes = {"Ucla": "UCLA", "Uc ": "UC ", "Usc": "USC", "Ucsf": "UCSF", "Ucsd": "UCSD", "Uci ": "UCI ",
             "Kfh - ": "Kaiser Foundation Hospital – ", "Kfh-": "Kaiser Foundation Hospital – "}
    for a, b in fixes.items():
        name = name.replace(a, b)
    return name


def zip_to_county(state_fips: str = "06") -> pl.DataFrame:
    """Each ZIP (ZCTA) assigned to the county holding most of its land area."""
    rel = pl.read_csv(RAW / "geo" / "zcta_county_2020.txt", separator="|", infer_schema_length=0)
    rel = rel.rename({rel.columns[0]: rel.columns[0].lstrip("\ufeff")})
    return (
        rel.filter(pl.col("GEOID_ZCTA5_20") != "", pl.col("GEOID_COUNTY_20").str.starts_with(state_fips))
        .with_columns(pl.col("AREALAND_PART").cast(pl.Int64))
        .sort("AREALAND_PART", descending=True)
        .unique("GEOID_ZCTA5_20", keep="first")
        .select(pl.col("GEOID_ZCTA5_20").alias("zip5"), pl.col("GEOID_COUNTY_20").alias("fips"),
                pl.col("NAMELSAD_COUNTY_20").str.replace(" County", "").alias("county"))
    )


def county_geojson(state_fips: str = "06") -> dict:
    gj = json.loads((RAW / "geo" / "us_counties.geojson").read_text())
    gj["features"] = [f for f in gj["features"] if f["id"].startswith(state_fips)]
    return gj


def rate_table(df: pl.DataFrame, by: list[str]) -> pl.DataFrame:
    return (
        df.group_by(by)
        .agg(pl.len().alias("n"), pl.col("address_mismatch").mean().alias("mismatch_rate"))
        .with_columns(pl.when(pl.col("n") >= MIN_CELL).then(pl.col("mismatch_rate")).alias("mismatch_rate"))
    )


def bh_type(tax: str | None) -> str | None:
    if not tax:
        return None
    return next((label for prefix, label in BH_TYPES.items() if tax.startswith(prefix)), None)


def build(state: str) -> None:
    APP.mkdir(parents=True, exist_ok=True)
    comp = pl.read_parquet(OUT / f"comparison_{state.lower()}.parquet")
    both = comp.filter(pl.col("in_medicare"), pl.col("address_mismatch").is_not_null())
    both = both.with_columns(
        pl.when(pl.col("is_bh")).then(pl.lit("Behavioral health")).otherwise(pl.lit("All other")).alias("group")
    )

    # Counties
    county = both.join(zip_to_county(), on="zip5", how="left")
    ct = rate_table(county.drop_nulls("fips"), ["fips", "county"])
    ct_bh = rate_table(county.drop_nulls("fips"), ["fips", "group"]).pivot(
        on="group", index="fips", values=["n", "mismatch_rate"]
    )
    ct.join(ct_bh, on="fips", how="left").sort("county").write_csv(APP / "county.csv")
    (APP / "ca_counties.geojson").write_text(json.dumps(county_geojson()))

    # Behavioral health provider types
    bt = both.filter(pl.col("is_bh")).with_columns(
        pl.col("primary_taxonomy").map_elements(bh_type, return_dtype=pl.Utf8).alias("bh_type")
    )
    rate_table(bt.drop_nulls("bh_type"), ["bh_type"]).sort("mismatch_rate", descending=True).write_csv(APP / "bh_types.csv")

    # Record staleness curve
    stale = both.with_columns(
        ((pl.lit(model_mod.SNAPSHOT) - pl.col("last_update_date")).dt.total_days() / 365.25)
        .floor().clip(upper_bound=15).cast(pl.Int32).alias("years_since_update")
    )
    rate_table(stale, ["group", "years_since_update"]).sort("group", "years_since_update").write_csv(APP / "staleness.csv")

    # Teaching hospitals
    rate_table(
        both.filter(pl.col("at_teaching_hospital")).with_columns(
            pl.col("teaching_hospital").map_elements(clean_hospital_name, return_dtype=pl.Utf8)
        ),
        ["teaching_hospital"],
    ).filter(
        pl.col("n") >= 300
    ).sort("mismatch_rate", descending=True).write_csv(APP / "teaching_hospitals.csv")
    th = both.with_columns(
        pl.when(pl.col("last_update_date") < pl.date(2021, 12, 1)).then(pl.lit("Not updated in 5+ years"))
        .otherwise(pl.lit("Updated in last 5 years")).alias("record_age"),
        pl.when(pl.col("at_teaching_hospital")).then(pl.lit("Teaching hospital")).otherwise(pl.lit("Other address"))
        .alias("address_type"),
    )
    rate_table(th, ["address_type", "record_age"]).sort("address_type", "record_age").write_csv(APP / "teaching_x_age.csv")

    # Group-level profile
    profile = both.group_by("group").agg(
        pl.len().alias("n"),
        pl.col("address_mismatch").mean().alias("address_mismatch"),
        pl.col("phone_mismatch").mean().alias("phone_mismatch"),
        pl.col("offers_telehealth").mean().alias("offers_telehealth"),
        (pl.col("max_group_size").fill_null(0) <= 1).mean().alias("solo_practice"),
        pl.col("medicare_all_out_of_state").mean().alias("medicare_only_out_of_state"),
    )
    profile.write_csv(APP / "group_profile.csv")

    # Verification sample (verdict counts only)
    ver = pl.read_csv(ver_mod.SAMPLE)
    ver.group_by("grp", "verdict").len("n").sort("grp", "n", descending=[False, True]).write_csv(APP / "verification.csv")

    # Headline numbers
    p = {r["group"]: r for r in profile.iter_rows(named=True)}
    v = ver["verdict"].to_list()
    resolved = [x for x in v if x != "unresolved"]
    est = ver_mod.estimates(ver)
    headline = {
        "state": state.upper(),
        "nppes_snapshot": str(model_mod.SNAPSHOT),
        "n_nppes_active_individuals": comp.height,
        "n_in_both": both.height,
        "n_bh": p["Behavioral health"]["n"],
        "bh_mismatch": p["Behavioral health"]["address_mismatch"],
        "other_mismatch": p["All other"]["address_mismatch"],
        "verified_n": len(v),
        "verified_resolved": len(resolved),
        "verified_real_error": est["real_error"]["rate"],
        "verified_real_error_ci": est["real_error"]["ci"],
        "verified_real_error_bh": est["real_error"]["groups"]["BH"]["rate"],
        "verified_real_error_other": est["real_error"]["groups"]["other"]["rate"],
        "nppes_share_of_wrong": est["nppes_share"]["rate"],
        "nppes_share_ci": est["nppes_share"]["ci"],
        "bh_share_of_mismatches": est["weights"]["BH"],
        "model": json.loads((OUT / f"model_effect_{state.lower()}.json").read_text()),
    }
    pl.read_csv(OUT / f"model_terms_{state.lower()}.csv").write_csv(APP / "model_terms.csv")
    (APP / "headline.json").write_text(json.dumps(headline, indent=2, default=float))
    print(f"wrote {len(list(APP.iterdir()))} files to {APP.relative_to(ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="CA")
    build(ap.parse_args().state)
