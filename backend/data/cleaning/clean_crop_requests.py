import pandas as pd
from pathlib import Path

# File paths
INPUT_FILE = Path("backend/data/Total number of requests per crop type CSV.csv")
OUTPUT_FILE = Path("backend/data/crop_requests_cleaned.csv")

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

# Keep شمام only from 2018 to 2023
df = df[~((df["crop"] == "شمام") & (df["year"] > 2023))].copy()

# Remove crops with gaps in their recorded years
continuous_crops = []

for crop, group in df.groupby("crop"):
    years = sorted(group["year"].astype(int).unique())
    expected_years = list(range(years[0], years[-1] + 1))

    if years == expected_years:
        continuous_crops.append(crop)

df = df[df["crop"].isin(continuous_crops)].copy()

# Sort and save
df["year"] = df["year"].astype(int)
df = df.sort_values(["crop", "year"]).reset_index(drop=True)

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")