import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sklearn.metrics import mean_absolute_error, mean_squared_error

warnings.filterwarnings("ignore")

# ---------------------------------------------------------
# Settings
# ---------------------------------------------------------
HERE = Path(__file__).resolve().parent
TRAIN_END = pd.Timestamp("2023-08-01")
TEST_START = pd.Timestamp("2023-09-01")
SHOW_ARIMA_SUMMARY = False   # set True to print the full ARIMA summary for each category
SHOW_PLOTS = True            # plots are always saved as PNG files; this controls the pop-up windows
OUTPUT_DIR = HERE / "model_comparison_dataset3"

# ---------------------------------------------------------
# STEP 1: Load the data  (this block is the only part that differs from Dataset 1)
# ---------------------------------------------------------
# LOAD_START
DATA_PATH = HERE.parent / "data" / "quantities_and_prices_cleaned.csv"
raw = pd.read_csv(DATA_PATH)
raw.columns = raw.columns.str.strip()
raw = raw.rename(columns={"السنوات": "year", "الأشهر": "month", "المنتجات": "category", "حجم المنتجات": "demand"})
# LOAD_END

raw["Date"] = pd.to_datetime(raw["year"].astype(str) + "-" + raw["month"].astype(str) + "-01")
raw["category"] = raw["category"].astype(str).str.strip()

# Remove الرطب because it only has 5 months of data
raw = raw[raw["category"] != "الرطب"]

# One national total per category per month (summed across regions / package types)
monthly = raw.groupby(["category", "Date"])["demand"].sum().reset_index()

print("File loaded successfully.")
print("Rows in file:", len(raw))
print("Categories:", sorted(monthly["category"].unique()))


# ---------------------------------------------------------
# STEP 4: Accuracy (error) metrics  - same as the supervisor's template
# ---------------------------------------------------------
def calculate_metrics(actual, predicted, model_name):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    mae = mean_absolute_error(actual, predicted)
    rmse = np.sqrt(mean_squared_error(actual, predicted))
    mape = np.mean(np.abs((actual - predicted) / actual)) * 100
    return {
        "Model": model_name,
        "MAE": round(mae, 2),
        "RMSE": round(rmse, 2),
        "MAPE (%)": round(mape, 2),
    }


# ---------------------------------------------------------
# STEP 3: The forecasting models (each returns a Series aligned with the test index)
# ---------------------------------------------------------
def naive_model(train, test):
    # Baseline: repeat the last training value
    return pd.Series(np.repeat(train.iloc[-1], len(test)), index=test.index)


def arima_model(train, test, category):
    # ARIMA(1,1,1) is the simple starting point suggested for monthly data
    fit = ARIMA(train, order=(1, 1, 1)).fit()
    if SHOW_ARIMA_SUMMARY:
        print(fit.summary())
    return pd.Series(np.asarray(fit.forecast(steps=len(test))), index=test.index)


def holt_model(train, test):
    # Exponential smoothing with an additive trend and NO seasonality
    # (12 training months = only one yearly cycle, not enough to estimate seasonality)
    fit = ExponentialSmoothing(train, trend="add", seasonal=None).fit()
    return pd.Series(np.asarray(fit.forecast(len(test))), index=test.index)


# ---------------------------------------------------------
# One category: split, forecast with every model, score, plot
# ---------------------------------------------------------
def run_category(category, series):
    # STEP 2: split into train (12 months) and test (last 3 months)
    train = series[series.index <= TRAIN_END]
    test = series[series.index >= TEST_START]

    forecasts = {
        "Naive Baseline": naive_model(train, test),
        "ARIMA(1,1,1)": arima_model(train, test, category),
        "Holt (trend)": holt_model(train, test),
    }

    rows = []
    for name, predicted in forecasts.items():
        row = calculate_metrics(test, predicted, name)
        row["Category"] = category
        rows.append(row)

    results = pd.DataFrame(rows)[["Category", "Model", "MAE", "RMSE", "MAPE (%)"]]
    print(f"\n==============================\nCategory: {category}\n==============================")
    print(results.drop(columns="Category").to_string(index=False))

    # STEP 5: plot training data, actual test data and every forecast
    colors = {"Naive Baseline": "gray", "ARIMA(1,1,1)": "red", "Holt (trend)": "orange"}
    plt.figure(figsize=(12, 6))
    plt.plot(train.index, train.values, label="Training Data", color="blue", marker="o")
    plt.plot(test.index, test.values, label="Actual (Test)", color="green", marker="o", linewidth=2)
    for name, predicted in forecasts.items():
        plt.plot(test.index, predicted.values, label=f"{name} Forecast",
                 color=colors[name], linestyle="--", marker="x")
    plt.axvline(x=train.index[-1], color="black", linestyle=":", label="Train/Test Split")
    plt.title(f"Quantity Forecast - {category}", fontsize=14)
    plt.xlabel("Date")
    plt.ylabel("Quantity")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / f"forecast_{category}.png", dpi=150)
    if SHOW_PLOTS:
        plt.show()
    plt.close()

    return results


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    all_results = []

    for category in sorted(monthly["category"].unique()):
        cat = monthly[monthly["category"] == category].set_index("Date")["demand"].sort_index()
        cat = cat.asfreq("MS")  # make the monthly frequency explicit for statsmodels
        all_results.append(run_category(category, cat))

    results_df = pd.concat(all_results, ignore_index=True)
    results_df.to_csv(OUTPUT_DIR / "model_comparison_results.csv", index=False, encoding="utf-8-sig")

    # Average error per model across the four categories
    print("\n==============================\nAverage error per model (all categories)\n==============================")
    print(results_df.groupby("Model")[["MAE", "RMSE", "MAPE (%)"]].mean().round(2).to_string())

    # STEP 6: bar chart comparing MAPE across models, per category
    pivot = results_df.pivot(index="Category", columns="Model", values="MAPE (%)")
    ax = pivot.plot(kind="bar", figsize=(11, 6), rot=0)
    ax.set_ylabel("MAPE (%)")
    ax.set_title("Forecast Error Comparison (Lower is Better)")
    ax.axhline(y=20, color="green", linestyle="--", label="Good threshold (20%)")
    ax.axhline(y=30, color="orange", linestyle="--", label="Acceptable threshold (30%)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "mape_comparison.png", dpi=150)
    if SHOW_PLOTS:
        plt.show()
    plt.close()

    print(f"\nSaved results and plots in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()