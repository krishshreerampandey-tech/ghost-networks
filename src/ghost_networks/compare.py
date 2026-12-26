"""Compare each provider's NPPES record against Medicare's Doctors & Clinicians file.

Fairness rule: Medicare lists one row per practice location, so a clinician can have
several addresses/phones there. An NPPES field only counts as a mismatch if it matches
NONE of that clinician's Medicare locations (we take the best match).

Usage:  uv run python -m ghost_networks.compare --state CA
"""

from __future__ import annotations

import argparse
import glob
from pathlib import Path

import duckdb
import polars as pl

from ghost_networks.normalize import (
    address_similarity,
    is_behavioral_health,
    normalize_address,
    normalize_phone,
)

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

ADDRESS_MATCH_THRESHOLD = 85  # justified by the sensitivity analysis, see docs/decisions


def load_medicare(nppes_path: Path) -> pl.DataFrame:
    """All Medicare location rows for clinicians who appear in the state NPPES extract."""
    dac = sorted(glob.glob(str(RAW / "dac_*" / "DAC_NationalDownloadableFile.csv")))[-1]
    sql = f"""
    SELECT DISTINCT
      CAST(d."NPI" AS BIGINT)  AS npi,
      d.adr_ln_1, d.adr_ln_2, d.ln_2_sprs,
      d."City/Town"            AS mcr_city,
      d."State"                AS mcr_state,
      LEFT(d."ZIP Code", 5)    AS mcr_zip5,
      d."Telephone Number"     AS mcr_phone,
      d.pri_spec               AS mcr_specialty,
      TRY_CAST(d.num_org_mem AS INTEGER) AS mcr_group_size,
      d.Telehlth               AS mcr_telehealth
    FROM read_csv('{dac}', header = true, all_varchar = true) d
    SEMI JOIN '{nppes_path}' n ON CAST(d."NPI" AS BIGINT) = n.npi
    """
    return duckdb.sql(sql).pl()


def load_nppes_secondary(nppes_path: Path) -> pl.DataFrame:
    """Secondary practice locations providers list in NPPES (separate 'pl_pfile')."""
    pl_file = [
        p for p in sorted(glob.glob(str(RAW / "nppes_*" / "pl_pfile_*.csv")))
        if not p.endswith("_fileheader.csv")
    ][-1]
    sql = f"""
    SELECT CAST(s."NPI" AS BIGINT) AS npi,
      s."Provider Secondary Practice Location Address- Address Line 1"  AS address_1,
      s."Provider Secondary Practice Location Address-  Address Line 2" AS address_2,
      LEFT(s."Provider Secondary Practice Location Address - Postal Code", 5) AS zip5,
      s."Provider Secondary Practice Location Address - Telephone Number"     AS phone
    FROM read_csv('{pl_file}', header = true, all_varchar = true) s
    SEMI JOIN '{nppes_path}' n ON CAST(s."NPI" AS BIGINT) = n.npi
    """
    return duckdb.sql(sql).pl()


def compare_state(state: str) -> Path:
    nppes_path = OUT / f"nppes_{state.lower()}.parquet"
    nppes = (
        pl.read_parquet(nppes_path)
        .filter(pl.col("entity_type") == 1, pl.col("deactivation_date").is_null())
    )
    mcr = load_medicare(nppes_path)

    # Clean both sides with the same rules.
    nppes = nppes.with_columns(
        pl.struct("address_1", "address_2")
        .map_elements(lambda r: normalize_address(r["address_1"], r["address_2"]), return_dtype=pl.Utf8)
        .alias("nppes_addr"),
        pl.col("phone").map_elements(normalize_phone, return_dtype=pl.Utf8).alias("nppes_phone"),
        pl.col("primary_taxonomy").map_elements(is_behavioral_health, return_dtype=pl.Boolean).alias("is_bh"),
    )
    mcr = mcr.with_columns(
        pl.struct("adr_ln_1", "adr_ln_2", "ln_2_sprs")
        # ln_2_sprs = 'Y' means Medicare marked line 2 as unreliable; drop it.
        .map_elements(
            lambda r: normalize_address(r["adr_ln_1"], None if r["ln_2_sprs"] == "Y" else r["adr_ln_2"]),
            return_dtype=pl.Utf8,
        )
        .alias("mcr_addr"),
        pl.col("mcr_phone").map_elements(normalize_phone, return_dtype=pl.Utf8).alias("mcr_phone_n"),
    )

    # NPPES locations = primary practice address + any secondary practice locations.
    secondary = load_nppes_secondary(nppes_path).with_columns(
        pl.struct("address_1", "address_2")
        .map_elements(lambda r: normalize_address(r["address_1"], r["address_2"]), return_dtype=pl.Utf8)
        .alias("nppes_addr"),
        pl.col("phone").map_elements(normalize_phone, return_dtype=pl.Utf8).alias("nppes_phone"),
    ).select("npi", "nppes_addr", "zip5", "nppes_phone")
    nppes_locs = pl.concat([nppes.select("npi", "nppes_addr", "zip5", "nppes_phone"), secondary])
    n_secondary = secondary.join(nppes.select("npi"), on="npi", how="semi").height
    print(f"added {n_secondary:,} secondary NPPES practice locations")

    # Every (NPPES location, Medicare location) pair for the same NPI, scored.
    pairs = nppes_locs.join(mcr, on="npi", how="inner")
    pairs = pairs.with_columns(
        # A blank address on either side can't be judged: score it null, not 0.
        pl.when((pl.col("nppes_addr") != "") & (pl.col("mcr_addr") != ""))
        .then(
            pl.struct("nppes_addr", "mcr_addr")
            .map_elements(lambda r: address_similarity(r["nppes_addr"], r["mcr_addr"]), return_dtype=pl.Float64)
        )
        .otherwise(None)
        .alias("addr_score"),
        ((pl.col("nppes_phone") != "") & (pl.col("nppes_phone") == pl.col("mcr_phone_n"))).alias("phone_eq"),
        (pl.col("mcr_phone_n") != "").alias("mcr_has_phone"),
    )

    # Collapse to one row per provider: best address score, any phone match.
    per_npi = pairs.group_by("npi").agg(
        pl.len().alias("n_medicare_locations"),
        pl.col("addr_score").max().alias("best_addr_score"),
        pl.col("phone_eq").any().alias("phone_matches_any"),
        pl.col("mcr_has_phone").any().alias("medicare_has_phone"),
        (pl.col("zip5") == pl.col("mcr_zip5")).any().alias("zip_matches_any"),
        pl.col("mcr_specialty").drop_nulls().first().alias("medicare_specialty"),
        pl.col("mcr_group_size").max().alias("max_group_size"),
        (pl.col("mcr_telehealth") == "Y").any().alias("offers_telehealth"),
        # Every Medicare location is out of state: often a telehealth platform's HQ.
        (pl.col("mcr_state") != state.upper()).all().alias("medicare_all_out_of_state"),
    )

    result = (
        nppes.join(per_npi, on="npi", how="left")
        .with_columns(
            pl.col("n_medicare_locations").is_not_null().alias("in_medicare"),
            (pl.col("best_addr_score") < ADDRESS_MATCH_THRESHOLD).alias("address_mismatch"),
            # Only judge phones when both sources actually list one.
            pl.when((pl.col("nppes_phone") != "") & pl.col("medicare_has_phone"))
            .then(~pl.col("phone_matches_any"))
            .otherwise(None)
            .alias("phone_mismatch"),
        )
    )
    dest = OUT / f"comparison_{state.lower()}.parquet"
    result.write_parquet(dest)
    print(f"wrote {result.height:,} rows ({result['in_medicare'].sum():,} in Medicare) -> {dest.relative_to(ROOT)}")
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="CA")
    compare_state(ap.parse_args().state)
