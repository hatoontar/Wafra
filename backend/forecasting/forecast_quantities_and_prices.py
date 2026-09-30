import pandas as pd
from prophet import Prophet


df = pd.read_csv(r"data\quantities_and_prices_cleaned.csv")

print("File loaded successfully.")
print("Rows:", len(df))


# Create a date column
df["Date"] = pd.to_datetime(
    df["السنوات"].astype(str)
    + "-"
    + df["الأشهر"].astype(str)
    + "-01"
)


# Aggregate quantity by category and month
monthly = (
    df.groupby(["المنتجات", "Date"])["حجم المنتجات"]
    .sum()
    .reset_index()
)


# Remove الرطب because it only has 5 months of data
monthly = monthly[monthly["المنتجات"] != "الرطب"]


# Split into training (80%) and testing (20%)
train = monthly[monthly["Date"] <= pd.Timestamp("2023-08-01")]
test = monthly[monthly["Date"] >= pd.Timestamp("2023-09-01")]


# Forecast each category separately
for category in train["المنتجات"].unique():

    print("\n==============================")
    print("Category:", category)
    print("==============================")

    category_train = train[train["المنتجات"] == category]

    # Prophet requires columns named ds and y
    prophet_train = category_train.rename(
        columns={
            "Date": "ds",
            "حجم المنتجات": "y"
        }
    )[["ds", "y"]]

    # Create and train the model
    model = Prophet()

    model.fit(prophet_train)

    # Create future dates for the 3 testing months
    future = pd.DataFrame({
        "ds": test[test["المنتجات"] == category]["Date"]
    })

    # Generate forecasts
    forecast = model.predict(future)

    # Display predictions
    predictions = forecast[["ds", "yhat"]]

    print("\nPredictions:")
    print(predictions.to_string(index=False))