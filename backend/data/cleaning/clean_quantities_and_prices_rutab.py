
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
# The original file contains extra rows before the headers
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
    "المنطقة": "region",
    "المنتجات": "category",
    "حجم المنتجات": "quantity",
    "السعر بالريال": "price_sar",
}

df = df.rename(columns=column_mapping)


# --------------------------------------------------
# Validate required columns
# --------------------------------------------------
required_columns = [
    "region",
    "year",
    "month",
    "category",
    "quantity",
    "price_sar",
]

missing_columns = [
    column for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(f"Missing columns: {missing_columns}")


# --------------------------------------------------
# Clean and preserve category names
# --------------------------------------------------
df["category"] = (
    df["category"]
    .astype("string")
    .str.strip()
)

df["original_category"] = df["category"]


# --------------------------------------------------
# Create Rutab dummy variable
# 1 = Rutab, 0 = Dates and other products
# --------------------------------------------------
df["is_rutab"] = (
    df["original_category"] == "الرطب"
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
numeric_columns = [
    "year",
    "month",
    "quantity",
    "price_sar",
]

for column in numeric_columns:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

if df[numeric_columns].isna().any().any():
    raise ValueError(
        "Missing or invalid year, month, quantity, or price values."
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
    & (df["original_category"] != "الرطب")
)

rutab_mask = (
    (df["Date"] >= pd.Timestamp("2023-07-01"))
    & (df["Date"] <= pd.Timestamp("2023-11-01"))
    & (df["original_category"] == "الرطب")
)

df = df[regular_mask | rutab_mask].copy()


# --------------------------------------------------
# Combine Rutab with Dates in the main category column
# Preserve original_category and is_rutab
# --------------------------------------------------
df.loc[
    df["original_category"] == "الرطب",
    "category"
] = "التمور"


# --------------------------------------------------
# Validation
# --------------------------------------------------
if df.empty:
    raise ValueError("No data remains after applying the filters.")

if df["category"].isna().any():
    raise ValueError("Missing category names found.")

if df["original_category"].isna().any():
    raise ValueError("Missing original category names found.")

duplicate_count = df.duplicated(
    subset=["region", "year", "month", "category"]
).sum()

if duplicate_count > 0:
    print(f"Warning: {duplicate_count} duplicate records found.")


# --------------------------------------------------
# Remove temporary date column
# --------------------------------------------------
df = df.drop(columns="Date")


# --------------------------------------------------
# Arrange columns consistently with Dataset 1
# --------------------------------------------------
df = df[
    [
        "region",
        "year",
        "month",
        "category",
        "quantity",
        "price_sar",
        "original_category",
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
print("Dates and other rows:", int((df["is_rutab"] == 0).sum()))
print("Duplicate records:", duplicate_count)
print("Saved to:", output_file)
