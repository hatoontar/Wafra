"""
Cleans the raw Dataset 1 CSV (volume/prices of agricultural products sold)
into a clean CSV, using the same rules already applied to Dataset 3:
  1. Merge rows that share the same (region, year, month, category) -
     a handful of rows appear twice in the raw file, so we sum their
     quantity/price instead of letting one silently overwrite the other.
  2. Drop the categories Wafra decided not to use: عضوي, اللحوم, بيض المائدة.
  3. Keep only the shared continuous period (same as Dataset 3):
     September 2022 - November 2023 for most categories,
     July 2023 - November 2023 for الرطب.
  4. Save the result as a clean CSV.

Usage:
    python clean_agricultural_sales.py input.csv output.csv
"""

import sys
import pandas as pd


def clean(input_path: str, output_path: str) -> None:
    df = pd.read_csv(input_path, encoding="utf-8-sig")
    df.columns = df.columns.astype(str).str.strip()
    df["category"] = df["category"].astype(str).str.strip()

    # Step 1: merge exact-duplicate (region, year, month, category) rows
    # by summing quantity and price - same treatment as the package-type
    # duplicates in Dataset 3.
    df = df.groupby(
        ["region", "year", "month", "category"], as_index=False
    )[["quantity", "price_sar"]].sum()

    # Step 2: remove categories not used by Wafra
    df = df[~df["category"].isin(["عضوي", "اللحوم", "بيض المائدة"])]

    # Step 3: keep the shared continuous period
    df["Date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str) + "-01"
    )
    df = df[
        (
            (df["Date"] >= pd.Timestamp("2022-09-01"))
            & (df["Date"] <= pd.Timestamp("2023-11-01"))
            & (df["category"] != "الرطب")
        )
        | (
            (df["Date"] >= pd.Timestamp("2023-07-01"))
            & (df["Date"] <= pd.Timestamp("2023-11-01"))
            & (df["category"] == "الرطب")
        )
    ]
    df = df.drop(columns="Date")

    df = df.sort_values(["region", "year", "month", "category"])
    df.to_csv(output_path, index=False, encoding="utf-8-sig")

    print("Cleaned Dataset 1 saved successfully.")
    print("Rows:", len(df))
    print("Categories:", df["category"].unique().tolist())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python clean_agricultural_sales.py input.csv output.csv")
        sys.exit(1)

    clean(sys.argv[1], sys.argv[2])