from pathlib import Path
import pandas as pd
from prophet import Prophet


# Resolved relative to this script's own location (backend/forecasting/),
# not the current working directory - so it works whether you run this
# from VS Code, a terminal opened in backend/, or one opened in
# backend/forecasting/. Assumes the cleaned CSV lives in backend/data/.
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "volume_and_prices_cleaned.csv"

df = pd.read_csv(DATA_PATH)

print("File loaded successfully.")
print("Rows:", len(df))


# Create a date column
df["Date"] = pd.to_datetime(
    df["year"].astype(str)
    + "-"
    + df["month"].astype(str)
    + "-01"
)


# Aggregate quantity by category and month (sums across all regions)
monthly = (
    df.groupby(["category", "Date"])["quantity"]
    .sum()
    .reset_index()
)


# Remove الرطب because it only has 5 months of data
monthly = monthly[monthly["category"] != "الرطب"]


# Split into training (80%, Sep 2022-Aug 2023) and testing (20%, Sep-Nov 2023)
train = monthly[monthly["Date"] <= pd.Timestamp("2023-08-01")]
test = monthly[monthly["Date"] >= pd.Timestamp("2023-09-01")]


# Collect results here so we can print a final error summary
all_predictions = []

# Forecast each category separately
for category in train["category"].unique():

    print("\n==============================")
    print("Category:", category)
    print("==============================")

    category_train = train[train["category"] == category]

    # Prophet requires columns named ds and y
    prophet_train = category_train.rename(
        columns={
            "Date": "ds",
            "quantity": "y"
        }
    )[["ds", "y"]]

    # Create and train the model.
    # Yearly seasonality is turned off on purpose: we only have 12 months
    # of training data (one yearly cycle), not enough for Prophet to learn
    # a reliable seasonal pattern, so the model relies on trend only.
    model = Prophet(
        yearly_seasonality=False,
        weekly_seasonality=False,
        daily_seasonality=False,
    )

    model.fit(prophet_train)

    # Create future dates for the 3 testing months
    category_test = test[test["category"] == category]
    future = pd.DataFrame({"ds": category_test["Date"]})

    # Generate forecasts
    forecast = model.predict(future)

    # Compare predictions to what actually happened in Sep-Nov 2023
    predictions = forecast[["ds", "yhat"]].merge(
        category_test.rename(columns={"Date": "ds", "quantity": "y_actual"}),
        on="ds",
    )
    predictions["abs_error"] = (predictions["y_actual"] - predictions["yhat"]).abs()
    predictions["pct_error"] = (
        (predictions["y_actual"] - predictions["yhat"]) / predictions["y_actual"] * 100
    )
    predictions["category"] = category

    print("\nPredictions vs actual:")
    print(
        predictions[["ds", "y_actual", "yhat", "abs_error", "pct_error"]]
        .to_string(index=False)
    )

    all_predictions.append(predictions)


# Error summary across all categories (MAE + MAPE - both are error
# metrics, lower is better), for comparing against Dataset 3's results
# using the exact same train/test split and the exact same metrics.
# Sorted only so the table is easier to read - not meant as a ranking.
results = pd.concat(all_predictions, ignore_index=True)

summary = (
    results.groupby("category")
    .apply(lambda g: pd.Series({
        "MAE": g["abs_error"].mean(),
        "MAPE_%": g["pct_error"].abs().mean(),
    }))
    .reset_index()
    .sort_values("MAPE_%")
)

print("\n==============================")
print("Error summary (Dataset 1)")
print("==============================")
print(summary.to_string(index=False))

results.to_csv("forecast_results_dataset1.csv", index=False, encoding="utf-8-sig")
summary.to_csv("forecast_summary_dataset1.csv", index=False, encoding="utf-8-sig")
print("\nSaved: forecast_results_dataset1.csv, forecast_summary_dataset1.csv")