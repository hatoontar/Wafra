

import pandas as pd
from pathlib import Path


# --------------------------------------------------
# File paths
# --------------------------------------------------
DATA_FOLDER = Path(__file__).resolve().parent.parent

input_file = (
    DATA_FOLDER
    / "Quantities and average prices of agricultural products sold 2024.csv"
)

output_file = (
    DATA_FOLDER
    / "quantities_and_prices_cleaned_for_forecasting.csv"
)


# --------------------------------------------------
# Read the dataset
# --------------------------------------------------
df = pd.read_csv(input_file, skiprows=7)


# --------------------------------------------------
# Remove empty columns and clean column names
# --------------------------------------------------
df = df.loc[
    :,
    ~df.columns.astype(str).str.startswith("Unnamed")
]

df.columns = df.columns.astype(str).str.strip()


# --------------------------------------------------
# Remove unnecessary column if present
# --------------------------------------------------
if "حزم المنتج" in df.columns:
    df = df.drop(columns="حزم المنتج")


# --------------------------------------------------
# Rename Arabic column names to English
# --------------------------------------------------
column_mapping = {
    "السنوات": "year",
    "الأشهر": "month",
    "المنتجات": "category",
    "حجم المنتجات": "quantity",
}

df = df.rename(columns=column_mapping)


# --------------------------------------------------
# Validate required columns
# --------------------------------------------------
required_columns = [
    "year",
    "month",
    "category",
    "quantity",
]

missing_columns = [
    column for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(f"Missing columns: {missing_columns}")


# --------------------------------------------------
# Clean category names
# --------------------------------------------------
df["category"] = (
    df["category"]
    .astype("string")
    .str.strip()
)


# --------------------------------------------------
# Create Rutab dummy variable BEFORE renaming
# 1 = Rutab
# 0 = Regular dates and other products
# --------------------------------------------------
df["is_rutab"] = (
    df["category"] == "الرطب"
).astype(int)


# --------------------------------------------------
# Remove excluded categories
# --------------------------------------------------
excluded_categories = [
    "عضوي",
    "اللحوم",
    "بيض المائدة",
]

df = df[
    ~df["category"].isin(excluded_categories)
].copy()


# --------------------------------------------------
# Convert numeric columns
# --------------------------------------------------
for column in ["year", "month", "quantity"]:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

if df[["year", "month", "quantity"]].isna().any().any():
    raise ValueError(
        "Missing or invalid year, month, or quantity values."
    )

df["year"] = df["year"].astype(int)
df["month"] = df["month"].astype(int)


# --------------------------------------------------
# Validate month values
# --------------------------------------------------
if not df["month"].between(1, 12).all():
    raise ValueError("Invalid month values found.")


# --------------------------------------------------
# Create temporary date column
# --------------------------------------------------
df["Date"] = pd.to_datetime(
    dict(
        year=df["year"],
        month=df["month"],
        day=1,
    ),
    errors="coerce",
)

if df["Date"].isna().any():
    raise ValueError("Invalid dates found in the dataset.")


# --------------------------------------------------
# Apply the agreed date ranges
# Regular products: September 2022 - November 2023
# Rutab: July 2023 - November 2023
# --------------------------------------------------
regular_mask = (
    (df["Date"] >= pd.Timestamp("2022-09-01"))
    & (df["Date"] <= pd.Timestamp("2023-11-01"))
    & (df["is_rutab"] == 0)
)

rutab_mask = (
    (df["Date"] >= pd.Timestamp("2023-07-01"))
    & (df["Date"] <= pd.Timestamp("2023-11-01"))
    & (df["is_rutab"] == 1)
)

df = df[regular_mask | rutab_mask].copy()


# --------------------------------------------------
# Rename Rutab to Dates
# Keep is_rutab to distinguish the two
# --------------------------------------------------
df.loc[
    df["is_rutab"] == 1,
    "category"
] = "التمور"


# --------------------------------------------------
# Validate remaining data
# --------------------------------------------------
if df.empty:
    raise ValueError("No data remains after applying the filters.")

if df["category"].isna().any():
    raise ValueError("Missing category names found.")


# --------------------------------------------------
# Aggregate quantities nationally
# Keep regular dates and Rutab separate
# --------------------------------------------------
group_columns = [
    "year",
    "month",
    "category",
    "is_rutab",
]

df = (
    df.groupby(group_columns, as_index=False)
    .agg(quantity=("quantity", "sum"))
)


# --------------------------------------------------
# Sort records
# --------------------------------------------------
df = df.sort_values(
    ["category", "is_rutab", "year", "month"]
).reset_index(drop=True)


# --------------------------------------------------
# Arrange final columns
# --------------------------------------------------
df = df[
    [
        "year",
        "month",
        "category",
        "quantity",
        "is_rutab",
    ]
]


# --------------------------------------------------
# Save cleaned dataset
# --------------------------------------------------
df.to_csv(
    output_file,
    index=False,
    encoding="utf-8-sig",
)


# --------------------------------------------------
# Summary
# --------------------------------------------------
print("Cleaned Dataset 3 saved successfully.")
print("Rows:", len(df))
print("Categories:", df["category"].unique().tolist())
print("Columns:", df.columns.tolist())
print("Rutab rows:", int(df["is_rutab"].sum()))
print("Regular dates and other rows:", int((df["is_rutab"] == 0).sum()))
print(
    "Duplicate records after aggregation:",
    df.duplicated(subset=group_columns).sum()
)
print("Saved to:", output_file)
