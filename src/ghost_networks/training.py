"""Flag NPPES addresses that sit at a teaching hospital.

Hypothesis (from the verification pilot): clinicians get their NPI during residency or
fellowship, list the training hospital as their practice address, and never update it
after they leave. If true, NPPES addresses at teaching hospitals should disagree with
Medicare far more often than other addresses, especially for older records.

Teaching hospital list: CMS Open Payments (reporting entities resources page).
Usage:  uv run python -m ghost_networks.training --state CA
"""

from __future__ import annotations

import argparse
import glob
from pathlib import Path

import polars as pl

from ghost_networks.normalize import address_similarity, normalize_address

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

COLS = ["ccn", "tin", "hospital_name", "legal_name", "cr_street", "cr_po_box", "cr_city", "cr_state",
        "cr_zip", "np_street_1", "np_street_2", "np_city", "np_state", "np_zip"]


def load_teaching_hospitals(state: str) -> pl.DataFrame:
    path = sorted(glob.glob(str(RAW / "teaching_hospitals" / "th_*.xlsx")))[-1]
    raw = pl.read_excel(path, has_header=False, infer_schema_length=0)
    df = raw.slice(5)  # rows 0-4 are title, notes and two header rows
    df.columns = COLS
    df = df.filter((pl.col("cr_state") == state.upper()) | (pl.col("np_state") == state.upper()))
    # Each hospital can have two addresses (cost report + NPPES); keep both as candidates.
    cost = df.select("hospital_name", pl.col("cr_street").alias("street"), pl.lit(None, pl.Utf8).alias("street2"),
                     pl.col("cr_zip").str.slice(0, 5).alias("zip5"))
    npp = df.select("hospital_name", pl.col("np_street_1").alias("street"), pl.col("np_street_2").alias("street2"),
                    pl.col("np_zip").str.slice(0, 5).alias("zip5"))
    addrs = pl.concat([cost, npp]).drop_nulls(["street", "zip5"])
    return addrs.with_columns(
        pl.col("street").map_elements(lambda s: normalize_address(s), return_dtype=pl.Utf8).alias("th_addr")
    ).unique(["th_addr", "zip5"])


def flag_state(state: str) -> Path:
    th = load_teaching_hospitals(state)
    print(f"{th['hospital_name'].n_unique()} {state.upper()} teaching hospitals, {th.height} candidate addresses")
    comp_path = OUT / f"comparison_{state.lower()}.parquet"
    comp = pl.read_parquet(comp_path).drop(["at_teaching_hospital", "teaching_hospital"], strict=False)

    # Only compare addresses within the same ZIP (fast and avoids accidental matches).
    pairs = comp.select("npi", "nppes_addr", "zip5").join(th, on="zip5", how="inner").with_columns(
        pl.struct("nppes_addr", "th_addr")
        .map_elements(lambda r: address_similarity(r["nppes_addr"], r["th_addr"]), return_dtype=pl.Float64)
        .alias("th_score")
    )
    hits = (
        pairs.filter(pl.col("th_score") >= 85)
        .sort("th_score", descending=True)
        .unique("npi", keep="first")
        .select("npi", pl.col("hospital_name").alias("teaching_hospital"))
    )
    out = comp.join(hits, on="npi", how="left").with_columns(
        pl.col("teaching_hospital").is_not_null().alias("at_teaching_hospital")
    )
    out.write_parquet(comp_path)
    print(f"{out['at_teaching_hospital'].sum():,} providers list a teaching hospital as their NPPES address")
    return comp_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="CA")
    flag_state(ap.parse_args().state)
