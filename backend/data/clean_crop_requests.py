"""
Cleans the raw "Total Number of Requests per Crop Type" CSV (Saudi Open
Data Portal) into a clean CSV ready to load into the CropDemandRequests
Django model.

What this script does, in order:
  1. Reads the raw file (year, crop, requests).
  2. Fixes a handful of crop names that are really the same crop, just
     spelled two different ways (typos/transliteration differences).
  3. Because merging those names can make two rows land on the same
     (year, crop) combination, it sums their request counts together
     instead of just relabeling - otherwise one row would silently
     overwrite the other and you'd lose data.
  4. Drops any crop that doesn't have at least MIN_YEARS years of data,
     since a crop with only 1-2 data points can't show a real trend.
  5. Saves the result as a clean CSV.

Usage:
    python clean_crop_requests.py input.csv output.csv
"""

import sys
import pandas as pd

# Crop names that are really the same crop, spelled two different ways.
# Found by comparing which years each name appears in - the "wrong"
# spelling always showed up in years that overlap with the "correct" one.
RENAME_MAP = {
    "مورنجا": "مورينجا",       # missing letter -> moringa
    "كرافس": "كرفس",           # alternate transliteration -> celery
    "قريب فروت": "جريب فروت",  # ق/ج mix-up -> grapefruit
}

# Minimum number of distinct years a crop must appear in to be kept.
MIN_YEARS = 4


def clean(input_path: str, output_path: str) -> None:
    df = pd.read_csv(input_path, encoding="utf-8-sig")
    df.columns = ["year", "crop", "requests"]
    df["crop"] = df["crop"].str.strip()

    # Step 1: fix the spelling variants
    df["crop"] = df["crop"].replace(RENAME_MAP)

    # Step 2: after renaming, some (year, crop) combinations now appear
    # twice (e.g. the "wrong" and "correct" spelling both had a 2022 row).
    # Summing collapses those into one row with the combined request count.
    df = df.groupby(["year", "crop"], as_index=False)["requests"].sum()

    # Step 3: keep only crops with enough history to show a real trend.
    years_per_crop = df.groupby("crop")["year"].nunique()
    crops_to_keep = years_per_crop[years_per_crop >= MIN_YEARS].index
    df = df[df["crop"].isin(crops_to_keep)]

    df = df.sort_values(["crop", "year"])
    df.to_csv(output_path, index=False, encoding="utf-8-sig")

    print(f"Done. Kept {df['crop'].nunique()} crops, {len(df)} rows.")
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python clean_crop_requests.py input.csv output.csv")
        sys.exit(1)

    clean(sys.argv[1], sys.argv[2])