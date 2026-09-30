import pandas as pd


input_file = r"data\Quantities and average prices of agricultural products sold 2024.csv"
output_file = r"data\Quantities and average prices of agricultural products sold 2024_cleaned.csv"


# Read the dataset
df = pd.read_csv(input_file, skiprows=7)


# Remove empty columns
df = df.loc[:, ~df.columns.astype(str).str.startswith("Unnamed")]


# Clean column names
df.columns = df.columns.astype(str).str.strip()


# Clean category names
df["المنتجات"] = df["المنتجات"].astype(str).str.strip()


# Remove categories not used by Wafra
df = df[~df["المنتجات"].isin(["عضوي", "اللحوم", "بيض المائدة"])]


# Create a date column
df["Date"] = pd.to_datetime(
    df["السنوات"].astype(str) + "-" +
    df["الأشهر"].astype(str) + "-01"
)


# Keep the shared continuous period
# For most categories: September 2022 to November 2023
# For الرطب: July 2023 to November 2023
df = df[
    (
        (df["Date"] >= pd.Timestamp("2022-09-01")) &
        (df["Date"] <= pd.Timestamp("2023-11-01")) &
        (df["المنتجات"] != "الرطب")
    )
    |
    (
        (df["Date"] >= pd.Timestamp("2023-07-01")) &
        (df["Date"] <= pd.Timestamp("2023-11-01")) &
        (df["المنتجات"] == "الرطب")
    )
]


# Remove the temporary date column
df = df.drop(columns="Date")


# Save the cleaned dataset
df.to_csv(output_file, index=False, encoding="utf-8-sig")


print("Cleaned Dataset 3 saved successfully.")
print("Rows:", len(df))
print("Categories:", df["المنتجات"].unique().tolist())