"""Dataset 2 cleaning: validate, forward-fill, then group leafy vegetables.
Run directly for the default files or call clean_dataset with upload paths.
"""

import pandas as pd
import numpy as np
from pathlib import Path

# File paths
DATA_FOLDER = Path(__file__).resolve().parent.parent
MISSING_THRESHOLD = 0.05
INPUT_FILE = DATA_FOLDER / "Total number of requests per crop type CSV.csv"
OUTPUT_FILE = DATA_FOLDER / "crop_requests_cleaned.csv"
GROUPED_FILE = DATA_FOLDER / "crop_requests_grouped.csv"
LEAFY_AUDIT_FILE = DATA_FOLDER / "crop_requests_leafy_audit.csv"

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


def check_paths(input_file, *outputs):
    """The source file must never be overwritten, and no two outputs may clash."""

    resolved = [p.resolve() for p in outputs]

    if input_file.resolve() in resolved:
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




def clean_dataset(input_file=INPUT_FILE, output_file=OUTPUT_FILE,
                  grouped_file=GROUPED_FILE, leafy_audit_file=LEAFY_AUDIT_FILE,
                  missing_audit_file=None, new_crops_file=None):
    input_file, output_file, grouped_file, leafy_audit_file = map(
        Path, (input_file, output_file, grouped_file, leafy_audit_file))
    missing_audit_file = Path(missing_audit_file or output_file.with_name("crop_requests_missing_audit.csv"))
    new_crops_file = Path(new_crops_file or output_file.with_name("crop_requests_new_crops.csv"))
    check_paths(input_file, output_file, grouped_file, leafy_audit_file, missing_audit_file, new_crops_file)
    # Validate the original source format before preprocessing.
    df = pd.read_csv(input_file, encoding="utf-8-sig", keep_default_na=False)
    df.columns = df.columns.str.strip()
    columns = {"السنة": "year", "اسم المحصول": "crop", "عدد الطلبات": "requests"}
    if len(df.columns) != len(columns) or set(df.columns) != set(columns):
        raise ValueError("Invalid crop dataset format: expected the three original source columns.")
    if df.empty:
        raise ValueError("The dataset is empty.")
    df = df.rename(columns=columns)
    df["crop"] = df["crop"].astype(str).str.strip()
    if df["crop"].eq("").any():
        raise ValueError("Missing crop name.")

    if not df["crop"].map(
        lambda name: any(char.isalpha() for char in name)
    ).all():
        raise ValueError("Invalid crop name. Crop names must contain letters.")
    years = pd.to_numeric(df["year"], errors="coerce")
    if not np.isfinite(years).all() or (years % 1 != 0).any() or not years.between(1, 9998).all():
        raise ValueError("Years must be valid whole calendar years.")
    df["year"] = years.astype(int)
    raw_requests = df["requests"].astype(str).str.strip()
    requests = pd.to_numeric(raw_requests, errors="coerce")
    invalid = raw_requests.ne("") & ~np.isfinite(requests)
    if invalid.any() or (requests < 0).any():
        raise ValueError("Request counts must be numeric, finite and non-negative, or blank if missing.")
    df["requests"] = requests
    end_year = int(df["year"].max())

    df["crop"] = df["crop"].replace(CROP_MAPPING)
    new_names = set(df["crop"]) - set(SELECTED_CROPS)
    df = df.groupby(["crop", "year"], as_index=False)["requests"].agg(
        lambda values: values.sum(skipna=False))
    supported = df[df["crop"].isin(SELECTED_CROPS)]
    absent = sorted(set(SELECTED_CROPS) - set(supported.loc[supported["requests"].notna(), "crop"]))
    if absent:
        raise ValueError(f"Supported crops without valid observations: {absent}")
    series_by_crop = {}
    expected_count = missing_count = 0
    for crop, group in supported.groupby("crop"):
        series = group.set_index("year")["requests"].sort_index()
        series = series.reindex(range(int(series.first_valid_index()), end_year + 1))
        series_by_crop[crop] = series
        expected_count += len(series)
        missing_count += int(series.isna().sum())
    fraction = missing_count / expected_count
    print(f"Missing observations: {missing_count}/{expected_count} ({fraction:.2%})")
    if fraction >= MISSING_THRESHOLD:
        raise ValueError("Missing observations reach or exceed the 5% threshold.")
    cleaned, audit = [], []
    for crop, series in series_by_crop.items():
        filled = series.ffill()
        for year, value in series.items():
            if pd.notna(value):
                source_year = year
            else:
                audit.append({"crop": crop, "missing_year": year, "source_year": source_year,
                              "imputed_value": filled.loc[year]})
        cleaned.append(pd.DataFrame({"crop": crop, "year": filled.index, "requests": filled.values}))
    cleaned = pd.concat(cleaned, ignore_index=True).sort_values(["crop", "year"]).reset_index(drop=True)
    if (cleaned["requests"] % 1 == 0).all():
        cleaned["requests"] = cleaned["requests"].astype(int)
    grouped, leafy_audit = group_leafy_vegetables(cleaned)
    if not grouped.groupby("crop")["year"].max().eq(end_year).all():
        raise ValueError("Grouped crops do not share the common ending year.")
    # Unsupported crops are cleaned separately and never enter the supported
    # missing-value threshold or the database loader inputs.
    extra_rows = []
    for crop, group in df[df["crop"].isin(new_names)].groupby("crop"):
        series = group.set_index("year")["requests"].sort_index()
        first = series.first_valid_index()
        if first is None:
            # Preserve the crop label for the later insufficient-history review.
            extra_rows.append(pd.DataFrame({"crop": crop, "year": series.index,
                "requests": series.values, "is_imputed": False,
                "genuine_observations": 0, "missing_percentage": 100.0}))
            continue
        series = series.reindex(range(int(first), end_year + 1))
        missing = series.isna()
        filled = series.ffill()
        for year, value in series.items():
            if pd.notna(value):
                source_year = year
            else:
                audit.append({"crop": crop, "missing_year": year,
                              "source_year": source_year, "imputed_value": filled.loc[year]})
        extra_rows.append(pd.DataFrame({"crop": crop, "year": series.index,
            "requests": filled.values, "is_imputed": missing.values,
            "genuine_observations": int(series.notna().sum()),
            "missing_percentage": 100 * missing.mean()}))
    extra_columns = ["crop", "year", "requests", "is_imputed",
                     "genuine_observations", "missing_percentage"]
    new_crops = (pd.concat(extra_rows, ignore_index=True).sort_values(["crop", "year"])
                 if extra_rows else pd.DataFrame(columns=extra_columns))
    missing_audit = pd.DataFrame(audit, columns=["crop", "missing_year", "source_year", "imputed_value"])
    for frame, path in [(cleaned, output_file), (grouped, grouped_file),
                        (leafy_audit, leafy_audit_file), (missing_audit, missing_audit_file),
                        (new_crops, new_crops_file)]:
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"Cleaned: {cleaned['crop'].nunique()} crops, {len(cleaned)} rows")
    print(f"Grouped: {grouped['crop'].nunique()} crops, {len(grouped)} rows")
    print(f"Additional crop labels for review: {len(new_names)}")
    return grouped


if __name__ == "__main__":
    clean_dataset()
