import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")

# ---------------------------------------------------------
# Settings
# ---------------------------------------------------------
HERE = Path(__file__).resolve().parent
DATA_PATH = HERE.parent / "data" / "crop_requests_cleaned.csv"
TEST_YEARS = [2023, 2024, 2025]   # each year is predicted using ONLY the years before it
MIN_TRAIN_YEARS = 3               # a crop needs at least 3 earlier years to be tested
SHOW_PLOTS = True                 # plots are always saved as PNG files; this controls the pop-up windows
OUTPUT_DIR = HERE / "model_comparison_dataset2"

# ---------------------------------------------------------
# STEP 1: Load the data (one row per crop and year)
# ---------------------------------------------------------
raw = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
raw["crop"] = raw["crop"].astype(str).str.strip()

# Table with one row per crop and one column per year.
# A year with no record stays EMPTY (NaN). It is never turned into zero.
table = raw.pivot(index="crop", columns="year", values="requests")

print("File loaded successfully.")
print("Rows in file:", len(raw))
print("Crops:", table.shape[0], "| Years:", int(table.columns.min()), "-", int(table.columns.max()))


# ---------------------------------------------------------
# STEP 2: The forecasting models
# Each model receives the earlier years of ONE crop (a Series indexed by year,
# without missing years) and the year to predict. It returns one number.
# ---------------------------------------------------------
def last_consecutive_run(history):
    # Holt needs equally spaced years, so use the last run of consecutive years
    years = history.index.to_list()
    start = len(years) - 1
    while start > 0 and years[start] - years[start - 1] == 1:
        start -= 1
    return history.iloc[start:]


def naive_model(history, target_year):
    # Baseline: repeat the last known value
    return history.iloc[-1]


def mean3_model(history, target_year):
    # Average of the last 3 known years
    return history.iloc[-3:].mean()


def trend5_model(history, target_year):
    # Straight line through the last 5 known years, extended to the target year
    recent = history.iloc[-5:]
    slope, intercept = np.polyfit(recent.index.values.astype(float), recent.values, 1)
    return max(slope * target_year + intercept, 0)


def holt_model(history, target_year):
    # Exponential smoothing with an additive trend and NO seasonality (yearly data)
    run = last_consecutive_run(history)
    if len(run) < 3:
        return np.nan
    fit = ExponentialSmoothing(run.values.astype(float), trend="add", seasonal=None).fit()
    steps = int(target_year - run.index[-1])
    return max(float(np.asarray(fit.forecast(steps))[-1]), 0)


MODELS = {
    "Naive (last year)": naive_model,
    "Mean of last 3 years": mean3_model,
    "Trend (last 5 years)": trend5_model,
    "Holt (trend)": holt_model,
}

# ---------------------------------------------------------
# STEP 3: Rolling test. For each crop and each test year, predict that year
# from the earlier years only, then compare with the real value.
# ---------------------------------------------------------
rows = []
for crop, series in table.iterrows():
    for test_year in TEST_YEARS:
        actual = series.get(test_year, np.nan)
        if pd.isna(actual):
            continue                                   # no real value to compare with
        history = series[series.index < test_year].dropna()
        if len(history) < MIN_TRAIN_YEARS:
            continue                                   # not enough earlier years
        last_value = history.iloc[-1]
        for model_name, model in MODELS.items():
            predicted = model(history, test_year)
            rows.append({
                "Crop": crop, "TestYear": test_year, "Model": model_name,
                "Actual": actual, "Predicted": round(float(predicted), 2) if pd.notna(predicted) else np.nan,
                "LastYear": last_value, "TrainYears": len(history),
            })

predictions = pd.DataFrame(rows).dropna(subset=["Predicted"])
print("Crops tested:", predictions["Crop"].nunique(), "| Tests per model:",
      int(predictions.groupby("Model").size().max()))


# ---------------------------------------------------------
# STEP 4: Accuracy (error) metrics
# MAPE is not used: request counts are small (many values are 1-5), so it explodes.
# ---------------------------------------------------------
def calculate_metrics(df):
    error = (df["Predicted"] - df["Actual"]).abs()
    mae = error.mean()
    rmse = np.sqrt(((df["Predicted"] - df["Actual"]) ** 2).mean())
    wape = error.sum() / df["Actual"].sum() * 100          # total error / total real requests
    moved = df["Actual"] != df["LastYear"]                  # direction only when the real value changed
    if (df["Predicted"] == df["LastYear"]).all():
        direction = np.nan                                  # Naive never predicts a change, so direction does not apply
    else:
        direction = (np.sign(df["Predicted"] - df["LastYear"])[moved] ==
                     np.sign(df["Actual"] - df["LastYear"])[moved]).mean() * 100
    return pd.Series({"Tests": len(df), "MAE": round(mae, 2), "RMSE": round(rmse, 2),
                      "WAPE (%)": round(wape, 2), "Direction correct (%)": round(direction, 1)})


# ---------------------------------------------------------
# STEP 5: Results, CSV files and chart
# ---------------------------------------------------------
def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    overall = predictions.groupby("Model").apply(calculate_metrics).reindex([m for m in MODELS if m in set(predictions["Model"])])
    by_year = predictions.groupby(["TestYear", "Model"]).apply(calculate_metrics)

    print("\n==============================\nAll test years together\n==============================")
    print(overall.to_string())
    print("\n==============================\nBy test year (WAPE %)\n==============================")
    wape_table = by_year["WAPE (%)"].unstack("Model")
    wape_table = wape_table[[m for m in MODELS if m in wape_table.columns]]
    print(wape_table.to_string())

    predictions.to_csv(OUTPUT_DIR / "predictions_by_crop.csv", index=False, encoding="utf-8-sig")
    overall.to_csv(OUTPUT_DIR / "model_comparison_results.csv", encoding="utf-8-sig")
    by_year.to_csv(OUTPUT_DIR / "model_comparison_by_year.csv", encoding="utf-8-sig")

    # Chart: WAPE per model for every test year (lower is better)
    pivot = wape_table
    ax = pivot.plot(kind="bar", figsize=(11, 6), rot=0)
    ax.set_ylabel("WAPE (%)")
    ax.set_xlabel("Test year")
    ax.set_title("Crop Requests - Forecast Error Comparison (Lower is Better)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=4)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "wape_comparison.png", dpi=150)
    if SHOW_PLOTS:
        plt.show()
    plt.close()

    print(f"\nSaved results and plots in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()