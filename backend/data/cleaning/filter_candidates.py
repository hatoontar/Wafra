import pandas as pd

# 1. Load the cleaned dataset
df = pd.read_csv("backend/data/crop_requests_cleaned.csv")

# 2. Clean crop names and data types
df["crop"] = df["crop"].astype(str).str.strip()
df["year"] = pd.to_numeric(df["year"], errors="coerce")
df["requests"] = pd.to_numeric(df["requests"], errors="coerce")

# 3. Remove rows with missing or invalid values
df = df.dropna(subset=["crop", "year", "requests"]).copy()
df["year"] = df["year"].astype(int)

# 4. Standardize crop names
crop_aliases = {
    "شبث/ شبت": "شبت",
    "الحبة السوداء / حبة البركة": "الحبه السودا",
    "اللوز": "لوز",
    "كنار (سدر)": "سدر",
    "طماطم كرزي": "طماطم شيري",
    "طماطم كرزية": "طماطم شيري",
    "قرع عسلي": "يقطين",
    "قرع امريكي": "يقطين",
    "بنجر": "شمندر",
    "حبق": "ريحان",
    "ذرة / اعلاف": "ذرة",
}

df["crop"] = df["crop"].replace(crop_aliases)

# 5. Exclude items outside the project scope
excluded_crops = [
    "نخيل",
    "فسائل نخيل",
    "حليب ماعز",
    "زيت زيتون",
    "زيت المورنجا",
    "شاي اخضر Green Tea",
    "الأعشاب الطبية والعطرية Medical Herbs",
    "شتلات خضار",
    "شتلات فاكهة",
    "قرع",
    "بصل",
    "فلفل",
    "قشطة",
]

# 6. Remove honey, oil-related items, and excluded crops
df = df[
    ~df["crop"].str.contains(r"عسل|زيت", na=False)
    & ~df["crop"].isin(excluded_crops)
].copy()

# 7. Remove crop names containing English letters
df = df[
    ~df["crop"].str.contains(r"[a-zA-Z]", na=False)
].copy()

# 8. Combine duplicate records for the same crop and year
df = (
    df.groupby(["crop", "year"], as_index=False)
    .agg(requests=("requests", "sum"))
)

# 9. Keep only crops with continuous yearly records
continuous_crops = []

for crop, group in df.groupby("crop"):
    years = sorted(group["year"].unique())

    if years == list(range(years[0], years[-1] + 1)):
        continuous_crops.append(crop)

filtered = df[df["crop"].isin(continuous_crops)].copy()

# 10. Sort records by crop and year
filtered = filtered.sort_values(
    ["crop", "year"]
).reset_index(drop=True)

# 11. Save the candidate dataset
output_path = "backend/data/crop_candidates.csv"

filtered.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig",
)

# 12. Display results
print(filtered.to_string(index=False))
print(f"\nTotal records: {len(filtered)}")
print(f"Total unique crops: {filtered['crop'].nunique()}")
print(f"Results saved to: {output_path}")