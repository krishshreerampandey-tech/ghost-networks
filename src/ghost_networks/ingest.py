"""Extract one state's providers from the raw NPPES file into a slim Parquet table.

Why DuckDB: the NPPES CSV is ~11GB with 330 columns. DuckDB streams it and only
reads the columns we select, so this runs on a laptop in a few minutes without
loading the whole file into memory (pandas would need well over 11GB of RAM).

Usage:  uv run python -m ghost_networks.ingest --state CA
"""

from __future__ import annotations

import argparse
import glob
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

# A provider lists up to 15 taxonomy (specialty) codes; one is flagged primary.
_PRIMARY_TAXONOMY = "CASE\n" + "\n".join(
    f"    WHEN \"Healthcare Provider Primary Taxonomy Switch_{i}\" = 'Y' "
    f"THEN \"Healthcare Provider Taxonomy Code_{i}\""
    for i in range(1, 16)
) + "\n    ELSE \"Healthcare Provider Taxonomy Code_1\"\n  END"


def find_nppes_csv() -> Path:
    hits = [
        p for p in glob.glob(str(RAW / "nppes_*" / "npidata_pfile_*.csv"))
        if not p.endswith("_fileheader.csv")
    ]
    if not hits:
        raise FileNotFoundError("No NPPES npidata file found under data/raw/. Run the download step first.")
    return Path(sorted(hits)[-1])


def extract_state(state: str) -> Path:
    src = find_nppes_csv()
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"nppes_{state.lower()}.parquet"

    sql = f"""
    COPY (
      SELECT
        CAST("NPI" AS BIGINT)                                         AS npi,
        CAST("Entity Type Code" AS INTEGER)                           AS entity_type,  -- 1 = individual, 2 = organization
        "Provider Organization Name (Legal Business Name)"            AS org_name,
        "Provider Last Name (Legal Name)"                             AS last_name,
        "Provider First Name"                                         AS first_name,
        "Provider Credential Text"                                    AS credential,
        "Provider First Line Business Practice Location Address"      AS address_1,
        "Provider Second Line Business Practice Location Address"     AS address_2,
        "Provider Business Practice Location Address City Name"       AS city,
        "Provider Business Practice Location Address State Name"      AS state,
        LEFT("Provider Business Practice Location Address Postal Code", 5) AS zip5,
        "Provider Business Practice Location Address Telephone Number"     AS phone,
        strptime(NULLIF("Provider Enumeration Date", ''), '%m/%d/%Y')::DATE AS enumeration_date,
        strptime(NULLIF("Last Update Date", ''), '%m/%d/%Y')::DATE          AS last_update_date,
        strptime(NULLIF("NPI Deactivation Date", ''), '%m/%d/%Y')::DATE     AS deactivation_date,
        {_PRIMARY_TAXONOMY}                                           AS primary_taxonomy
      FROM read_csv('{src}', header = true, all_varchar = true)
      WHERE "Provider Business Practice Location Address State Name" = '{state.upper()}'
    ) TO '{dest}' (FORMAT parquet, COMPRESSION zstd);
    """
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")  # lower memory use on big scans
    con.execute(sql)
    n = con.execute(f"SELECT count(*) FROM '{dest}'").fetchone()[0]
    print(f"wrote {n:,} {state.upper()} providers -> {dest.relative_to(ROOT)}")
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="CA")
    extract_state(ap.parse_args().state)
