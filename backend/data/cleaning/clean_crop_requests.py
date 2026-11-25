
"""
Cleaning Code for Dataset 2 (Total Number of Requests per Crop Type)
====================================================================

Run from the project root folder (the folder that contains "backend"):
    python backend/data/cleaning/clean_crop_requests.py

Files
-----
Input  (never modified):  backend/data/Total number of requests per crop type CSV.csv
Output 1 (as before):     backend/data/crop_requests_cleaned.csv
                          24 selected crops, one row per crop and year.
                          Includes corrected Melon observations.
Output 2 (new):           backend/data/crop_requests_grouped.csv
                          Same as Output 1, but the six leafy vegetables are
                          replaced by ONE crop called "ورقيات".
                          This is the file the Forecasting Code reads.
Output 3 (new):           backend/data/crop_requests_leafy_audit.csv
                          One row per year: which of the six leafy crops have
                          a record, which are missing, and whether the year is
                          included in "ورقيات".

Leafy Vegetables rules
----------------------
* Crops: Lettuce, Arugula, Molokhia, Parsley, Mint, Leek.
  Green Onion is NOT part of the group and stays a separate crop.
* Yearly value = SUM of the six crops (not the average).
* A year is included only when ALL six crops have a record for that year.
  A missing record is never treated as zero.
* Leek's missing 2025 value is filled using its 2024 value.
* Melon's missing 2024 value is filled using its 2023 value; actual 2025 is retained.

Columns and encoding of the output files are unchanged:
crop, year, requests, saved as UTF-8 with BOM (utf-8-sig).
"""

import pandas as pd
from pathlib import Path

# File paths
INPUT_FILE = Path("data/Total number of requests per crop type CSV.csv")
OUTPUT_FILE = Path("data/crop_requests_cleaned.csv")
GROUPED_FILE = Path("data/crop_requests_grouped.csv")
LEAFY_AUDIT_FILE = Path("data/crop_requests_leafy_audit.csv")

# Selected crops
SELECTED_CROPS = [
    "تين",
    "رمان",
    "شمام",
    "ليمون اخضر",
    "بطيخ",
    "طماطم",
    "خيار",
    "باذنجان",
    "بطاطس",
    "جزر",
    "ثوم",
    "شمندر",
    "خس",
    "بصل احمر",
    "نعناع",
    "كراث",
    "ملوخية",
    "ذرة",
    "بقدونس",
    "تمر",
    "كوسه",
    "جرجير",
    "بصل اخضر",
    "قمح",

]

# Standardize crop names
CROP_MAPPING = {
    "بنجر": "شمندر",
    "ذرة / اعلاف": "ذرة",
    "ليمون أبو زهير": "ليمون اخضر",

}

# Leafy vegetables group: Arabic name in the data -> English name for the audit.
LEAFY_NAME = "ورقيات"
LEAFY_CROPS = {
    "خس": "Lettuce",
    "جرجير": "Arugula",
    "ملوخية": "Molokhia",
    "بقدونس": "Parsley",
    "نعناع": "Mint",
    "كراث": "Leek",
}
GREEN_ONION = "بصل اخضر"  # stays as a separate crop


def check_paths():
    """The source file must never be overwritten, and no two outputs may clash."""

    outputs = [OUTPUT_FILE, GROUPED_FILE, LEAFY_AUDIT_FILE]
    resolved = [p.resolve() for p in outputs]

    if INPUT_FILE.resolve() in resolved:
        raise ValueError("An output file would overwrite the source file.")

    if len(set(resolved)) != len(resolved):
        raise ValueError("Two outputs have the same path.")

    if GREEN_ONION in LEAFY_CROPS:
        raise ValueError("Green Onion must not be part of the leafy group.")


def group_leafy_vegetables(df):
    """
    Replace the six leafy crops by one yearly SUM, only for years in which
    all six crops have a record.

    Returns the grouped dataframe and the yearly audit table.
    """

    leafy_names = list(LEAFY_CROPS)

    # All six crops must exist in the cleaned data.
    absent = [c for c in leafy_names if c not in set(df["crop"])]

    if absent:
        raise ValueError(
            f"Leafy crops missing from the cleaned data: {absent}. "
            "They may have been removed by an earlier step."
        )

    members = df[df["crop"].isin(leafy_names)]

    # One row per year, one column per crop. A missing record stays empty (NaN).
    table = (
        members
        .pivot(index="year", columns="crop", values="requests")
        .reindex(columns=leafy_names)
    )

    all_years = range(int(table.index.min()), int(table.index.max()) + 1)

    table = table.reindex(all_years)
    table.index.name = "year"

    present = table.notna()

    n_present = present.sum(axis=1)

    complete = n_present == len(leafy_names)

    # SUM of the six crops, only for complete years.
    leafy_sum = table[complete].sum(axis=1)

    if leafy_sum.empty:
        raise ValueError(
            "No year has records for all six leafy crops, so "
            f"{LEAFY_NAME} cannot be created."
        )

    if (leafy_sum % 1 == 0).all():
        leafy_sum = leafy_sum.astype(int)

    # Independent check of the sum.
    check = (
        members[members["year"].isin(leafy_sum.index)]
        .groupby("year")["requests"]
        .sum()
    )

    if not (check.reindex(leafy_sum.index) == leafy_sum).all():
        raise ValueError("Leafy sum check failed.")

    # Audit table (English column names, one row per year).
    audit = table.rename(columns=LEAFY_CROPS).copy()

    audit.insert(0, "year", audit.index.astype(int))

    audit["n_crops_present"] = n_present.astype(int)

    audit["missing_crops"] = [
        ", ".join(
            LEAFY_CROPS[c] for c in leafy_names if not present.loc[y, c]
        )
        for y in table.index
    ]

    audit["leafy_requests"] = leafy_sum.reindex(table.index)

    audit["included_in_grouped_file"] = complete

    audit["reason"] = [
        "all six crops present" if complete.loc[y]
        else f"excluded: missing {audit.loc[y, 'missing_crops']}"
        for y in table.index
    ]

    audit = audit.reset_index(drop=True)

    # Show whole numbers without ".0"; missing records stay empty.
    for column in list(LEAFY_CROPS.values()) + ["leafy_requests"]:
        if (audit[column].dropna() % 1 == 0).all():
            audit[column] = audit[column].astype("Int64")

    # The included years must be consecutive (same rule as for every crop).
    included_years = sorted(int(y) for y in leafy_sum.index)

    expected_years = list(range(included_years[0], included_years[-1] + 1))

    if included_years != expected_years:
        raise ValueError(
            f"{LEAFY_NAME} has a gap in its included years: {included_years}. "
            "Check the audit table before continuing."
        )

    leafy_rows = pd.DataFrame({
        "crop": LEAFY_NAME,
        "year": included_years,
        "requests": leafy_sum.loc[included_years].values,
    })

    others = df[~df["crop"].isin(leafy_names)]

    grouped = pd.concat([others, leafy_rows], ignore_index=True)

    grouped["year"] = grouped["year"].astype(int)

    grouped = grouped.sort_values(["crop", "year"]).reset_index(drop=True)

    return grouped, audit


check_paths()

# Read the dataset and rename columns
df = pd.read_csv(INPUT_FILE, encoding="utf-8-sig")

df = df.rename(columns={
    "السنة": "year",
    "اسم المحصول": "crop",
    "عدد الطلبات": "requests",
})

df = df[["year", "crop", "requests"]].copy()

# Clean values
df["crop"] = df["crop"].astype(str).str.strip()
df["year"] = pd.to_numeric(df["year"], errors="coerce")
df["requests"] = pd.to_numeric(df["requests"], errors="coerce")
df = df.dropna(subset=["year", "crop", "requests"])

# Standardize crop names
df["crop"] = df["crop"].replace(CROP_MAPPING)

# Keep selected crops
df = df[df["crop"].isin(SELECTED_CROPS)].copy()

# Combine duplicate crop-year records
df = df.groupby(
    ["crop", "year"], as_index=False
)["requests"].sum()

# Impute missing Leek value for 2025 using its 2024 value
leek_2024 = df.loc[
    (df["crop"] == "كراث") & (df["year"] == 2024),
    "requests"
]

if len(leek_2024) != 1:
    raise ValueError("Expected exactly one Leek record for 2024.")

if not ((df["crop"] == "كراث") & (df["year"] == 2025)).any():
    df = pd.concat(
        [
            df,
            pd.DataFrame([{
                "crop": "كراث",
                "year": 2025,
                "requests": leek_2024.iloc[0]
            }])
        ],
        ignore_index=True
    )

    print(
        f"Leek 2025 imputed using its 2024 value: "
        f"{leek_2024.iloc[0]}"
    )

# Fill missing Melon 2024 from 2023, preserving any actual observations.
if not ((df["crop"] == "شمام") & (df["year"] == 2024)).any():
    melon_2023 = df.loc[(df["crop"] == "شمام") & (df["year"] == 2023), "requests"]
    if len(melon_2023) != 1:
        raise ValueError("Expected exactly one Melon record for 2023.")
    df = pd.concat([df, pd.DataFrame([{
        "crop": "شمام", "year": 2024, "requests": melon_2023.iloc[0]
    }])], ignore_index=True)
    print(f"Melon 2024 imputed using its 2023 value: {melon_2023.iloc[0]}")

# Remove crops with gaps in their recorded years
continuous_crops = []

for crop, group in df.groupby("crop"):
    years = sorted(group["year"].astype(int).unique())
    expected_years = list(range(years[0], years[-1] + 1))

    if years == expected_years:
        continuous_crops.append(crop)

removed_for_gaps = sorted(set(df["crop"]) - set(continuous_crops))

if removed_for_gaps:
    print("Crops removed because of gaps in their years:", removed_for_gaps)

df = df[df["crop"].isin(continuous_crops)].copy()

not_found = sorted(set(SELECTED_CROPS) - set(df["crop"]))

if not_found:
    print("Selected crops not in the final data:", not_found)

# Sort and save
df["year"] = df["year"].astype(int)
df = df.sort_values(["crop", "year"]).reset_index(drop=True)

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

# ------------------------------------------------------------------
# Group the six leafy vegetables (new). The cleaned file above is not changed.
# ------------------------------------------------------------------

grouped_df, leafy_audit = group_leafy_vegetables(df)

excluded = leafy_audit[~leafy_audit["included_in_grouped_file"]]

for _, row in excluded.iterrows():
    print(
        f"WARNING: {LEAFY_NAME} {int(row['year'])} excluded "
        f"(missing: {row['missing_crops']}). Not treated as zero."
    )

grouped_df.to_csv(GROUPED_FILE, index=False, encoding="utf-8-sig")
leafy_audit.to_csv(LEAFY_AUDIT_FILE, index=False, encoding="utf-8-sig")

leafy_years = grouped_df.loc[grouped_df["crop"] == LEAFY_NAME, "year"]

print(f"Source file (unchanged):   {INPUT_FILE}")
print(f"Cleaned file:  {OUTPUT_FILE}  ({df['crop'].nunique()} crops, {len(df)} rows)")
print(
    f"Grouped file:              {GROUPED_FILE}  "
    f"({grouped_df['crop'].nunique()} crops, {len(grouped_df)} rows)"
)
print(f"Leafy audit file:          {LEAFY_AUDIT_FILE}")
print(
    f"{LEAFY_NAME}: years {int(leafy_years.min())}-{int(leafy_years.max())} "
    f"({len(leafy_years)} years, sum of six crops)"
)
