import itertools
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
SHOW_PLOTS = True

DATASET = "volume_and_prices"

# ARIMA rule: p + d + q must be 3 or less
MAX_TOTAL = 3
MAX_D = 3
MIN_INNER_TRAIN = 6

OUTPUT_DIR = HERE / ("model_comparison_arima_tuning_" + DATASET)

# ---------------------------------------------------------
# STEP 1: Load the data
# ---------------------------------------------------------
DATA_PATH = HERE.parent / "data" / "volume_and_prices_cleaned.csv"
COLUMN_NAMES = {"quantity": "demand"}

raw = pd.read_csv(DATA_PATH)
raw.columns = raw.columns.str.strip()
raw = raw.rename(columns=COLUMN_NAMES)

raw["Date"] = pd.to_datetime(
    raw["year"].astype(str) + "-" +
    raw["month"].astype(str) + "-01"
)
raw["category"] = raw["category"].astype(str).str.strip()

# Remove الرطب because it only has 5 months of data
raw = raw[raw["category"] != "الرطب"]

# One national total per category per month (summed across regions)
monthly = raw.groupby(["category", "Date"])["demand"].sum().reset_index()

if (monthly["demand"] <= 0).any():
    raise ValueError(
        "Some monthly totals are zero or negative, so MAPE cannot be calculated. "
        "Check these rows first:\n"
        + monthly[monthly["demand"] <= 0].to_string()
    )

print("File loaded successfully.")
print("Rows in file:", len(raw))
print("Categories:", sorted(monthly["category"].unique()))


# ---------------------------------------------------------
# Accuracy (error) metrics
# ---------------------------------------------------------
def mape(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    return float(np.mean(np.abs((actual - predicted) / actual)) * 100)


def calculate_metrics(actual, predicted, model_name):
    if predicted is None:
        return {
            "Model": model_name,
            "MAE": np.nan,
            "RMSE": np.nan,
            "MAPE (%)": np.nan,
            "WAPE (%)": np.nan
        }

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    mae = mean_absolute_error(actual, predicted)
    rmse = np.sqrt(mean_squared_error(actual, predicted))
    wape = np.sum(np.abs(actual - predicted)) / np.sum(np.abs(actual)) * 100

    return {
        "Model": model_name,
        "MAE": round(mae, 2),
        "RMSE": round(rmse, 2),
        "MAPE (%)": round(mape(actual, predicted), 2),
        "WAPE (%)": round(wape, 2)
    }


# ---------------------------------------------------------
# The models
# ---------------------------------------------------------
def naive_model(train, test):
    return pd.Series(np.repeat(train.iloc[-1], len(test)), index=test.index)


def arima_forecast(series, order, steps):
    # d=0 -> the model includes a constant. d>0 -> no constant.
    trend = "c" if order[1] == 0 else "n"
    fit = ARIMA(series, order=order, trend=trend).fit()
    return np.asarray(fit.forecast(steps=steps), dtype=float)


def holt_model(train, test):
    fit = ExponentialSmoothing(
        train, trend="add", seasonal=None
    ).fit()
    return pd.Series(np.asarray(fit.forecast(len(test))), index=test.index)


# ---------------------------------------------------------
# ARIMA settings: every (p, d, q) with p + d + q <= 3
# ---------------------------------------------------------
def build_settings():
    settings = []

    for p, d, q in itertools.product(
        range(MAX_TOTAL + 1),
        range(MAX_D + 1),
        range(MAX_TOTAL + 1)
    ):
        if p + d + q <= MAX_TOTAL:
            settings.append((p, d, q))

    return settings


ARIMA_SETTINGS = build_settings()


def arima_name(order):
    return f"ARIMA({order[0]},{order[1]},{order[2]})"


VALIDATION_COLUMN = "Validation MAPE (%) (train only)"


def forecast_is_valid(predicted):
    # Unusable if it is not a number or is negative.
    return bool(np.all(np.isfinite(predicted)) and np.all(predicted >= 0))


def inner_validation_mape(train, order, horizon):
    """
    Rolling forecasts made inside the training months, scored with MAPE.
    The test months are never used here.
    """
    errors = []

    for end in range(MIN_INNER_TRAIN, len(train) - horizon + 1):
        sub = train.iloc[:end]
        actual = train.iloc[end:end + horizon].to_numpy(dtype=float)

        try:
            predicted = arima_forecast(sub, order, horizon)
        except Exception:
            return np.nan

        if not forecast_is_valid(predicted):
            return np.nan

        errors.append(mape(actual, predicted))

    return float(np.mean(errors)) if errors else np.nan


def run_all_settings(train, test, category):
    """
    Fit every setting and rank them by validation MAPE using training
    months only. Choose the first setting with a valid final forecast.
    """
    rows, forecasts = [], {}

    for order in ARIMA_SETTINGS:
        inner = inner_validation_mape(train, order, len(test))
        status, test_mape = "ok", np.nan

        try:
            predicted = arima_forecast(train, order, len(test))

            if forecast_is_valid(predicted):
                forecasts[order] = pd.Series(predicted, index=test.index)
                test_mape = mape(test, predicted)
            else:
                status = "invalid forecast (not a number or negative)"

        except Exception:
            status = "failed to fit"

        rows.append({
            "Category": category,
            "Setting": arima_name(order),
            "p+d+q": sum(order),
            "Status": status,
            VALIDATION_COLUMN: inner,
            "Test MAPE (%)": test_mape,
            "order": order
        })

    grid = pd.DataFrame(rows)

    # Rank by validation MAPE; ties go to the smaller p+d+q.
    ranked = grid[grid[VALIDATION_COLUMN].notna()].sort_values(
        [VALIDATION_COLUMN, "p+d+q"]
    )

    print(
        f"{len(ranked)} of {len(grid)} ARIMA settings had a valid "
        f"validation score for {category}"
    )

    best_order = None

    for _, row in ranked.iterrows():
        if row["order"] in forecasts:
            best_order = row["order"]
            break

        print(
            f"  skipped {row['Setting']} "
            f"(validation MAPE {row[VALIDATION_COLUMN]:.2f}%): "
            f"{row['Status']}"
        )

    if best_order is None:
        raise RuntimeError(
            f"No ARIMA setting could be fitted and validated for '{category}'. "
            "See the Status column of the settings table for the reasons."
        )

    rank_of = {
        order: i + 1
        for i, order in enumerate(ranked["order"])
    }

    grid["Validation rank"] = grid["order"].apply(
        lambda order: rank_of.get(order)
    )
    grid["Selected"] = grid["order"].apply(
        lambda order: order == best_order
    )

    return best_order, forecasts, grid.drop(columns="order")


# ---------------------------------------------------------
# One category: split, forecast with every model, score, plot
# ---------------------------------------------------------
def run_category(category, series):
    train = series[series.index <= TRAIN_END]
    test = series[series.index >= TEST_START]

    best_order, arima_forecasts, grid = run_all_settings(
        train, test, category
    )

    shown = {
        "Naive Baseline": naive_model(train, test),
        "ARIMA(1,1,1)": arima_forecasts.get((1, 1, 1)),
        "ARIMA (tuned)": arima_forecasts[best_order],
        "Holt (trend)": holt_model(train, test)
    }

    if shown["ARIMA(1,1,1)"] is None:
        print(
            "WARNING: ARIMA(1,1,1) could not be used for this category "
            "(see the Status column in arima_all_settings_tried.csv). "
            "Its row is left empty."
        )

    rows = []

    for name, predicted in shown.items():
        row = calculate_metrics(test, predicted, name)
        row["Category"] = category
        row["Tuned setting"] = (
            arima_name(best_order) if name == "ARIMA (tuned)" else ""
        )
        rows.append(row)

    results = pd.DataFrame(rows)[[
        "Category", "Model", "MAE", "RMSE",
        "MAPE (%)", "WAPE (%)", "Tuned setting"
    ]]

    print(
        f"\n==============================\n"
        f"Category: {category}\n"
        f"=============================="
    )
    print(
        results.drop(
            columns=["Category", "Tuned setting"]
        ).to_string(index=False)
    )

    hind = (
        grid.dropna(subset=["Test MAPE (%)"])
        .sort_values("Test MAPE (%)")
        .iloc[0]
    )

    print(f"Chosen from the training months only: {arima_name(best_order)}")
    print(
        f"For information only (hindsight, NOT a valid result): "
        f"best of {len(grid)} settings on the test months was "
        f"{hind['Setting']} with MAPE {hind['Test MAPE (%)']:.2f}%"
    )

    colors = {
        "Naive Baseline": "gray",
        "ARIMA(1,1,1)": "red",
        "ARIMA (tuned)": "purple",
        "Holt (trend)": "orange"
    }

    plt.figure(figsize=(12, 6))
    plt.plot(
        train.index, train.values,
        label="Training Data", color="blue", marker="o"
    )
    plt.plot(
        test.index, test.values,
        label="Actual (Test)", color="green", marker="o", linewidth=2
    )

    for name, predicted in shown.items():
        if predicted is None:
            continue

        label = (
            f"{name} {arima_name(best_order)[5:]} Forecast"
            if name == "ARIMA (tuned)"
            else f"{name} Forecast"
        )

        plt.plot(
            test.index, predicted.values,
            label=label, color=colors[name],
            linestyle="--", marker="x"
        )

    plt.axvline(
        x=train.index[-1],
        color="black",
        linestyle=":",
        label="Train/Test Split"
    )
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

    return results, grid


# ---------------------------------------------------------
# Get complete monthly series
# ---------------------------------------------------------
def get_complete_series(category, expected_months):
    """
    Return the monthly series only if every expected month is present.
    Missing months are never filled with zero or guessed.
    """
    cat = (
        monthly[monthly["category"] == category]
        .set_index("Date")["demand"]
        .sort_index()
    )

    missing = expected_months.difference(cat.index)

    if len(missing) > 0:
        raise ValueError(
            f"'{category}' is missing {len(missing)} month(s): "
            + ", ".join(m.strftime("%Y-%m") for m in missing)
            + ". Missing months are not filled with zero or guessed. "
            "Fix the data first."
        )

    return cat.reindex(expected_months).asfreq("MS")


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------
def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    # Every category must cover the same calendar months.
    expected_months = pd.date_range(
        monthly["Date"].min(),
        monthly["Date"].max(),
        freq="MS"
    )

    train_months = expected_months[expected_months <= TRAIN_END]
    test_months = expected_months[expected_months >= TEST_START]

    if (
        len(test_months) == 0
        or len(train_months) < MIN_INNER_TRAIN + len(test_months)
    ):
        raise ValueError(
            "The training/test split does not fit the months in the data. "
            "Check TRAIN_END and TEST_START."
        )

    print(
        f"Training window: {train_months[0]:%Y-%m} to "
        f"{train_months[-1]:%Y-%m} ({len(train_months)} months)"
    )
    print(
        f"Test window:     {test_months[0]:%Y-%m} to "
        f"{test_months[-1]:%Y-%m} ({len(test_months)} months)"
    )

    print(
        f"ARIMA settings tried ({len(ARIMA_SETTINGS)}, "
        f"each with p+d+q <= {MAX_TOTAL}):",
        ", ".join(arima_name(order) for order in ARIMA_SETTINGS)
    )

    all_results, all_grids = [], []

    for category in sorted(monthly["category"].unique()):
        cat = get_complete_series(category, expected_months)
        results, grid = run_category(category, cat)

        all_results.append(results)
        all_grids.append(grid)

    results_df = pd.concat(all_results, ignore_index=True)

    results_df.to_csv(
        OUTPUT_DIR / "model_comparison_results.csv",
        index=False,
        encoding="utf-8-sig"
    )

    pd.concat(all_grids, ignore_index=True).to_csv(
        OUTPUT_DIR / "arima_all_settings_tried.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print(
        "\n==============================\n"
        "Average error per model (all categories)\n"
        "=============================="
    )

    average = (
        results_df.groupby("Model")[
            ["MAE", "RMSE", "MAPE (%)", "WAPE (%)"]
        ].mean().round(2)
    )
    average["Categories scored"] = (
        results_df.groupby("Model")["MAPE (%)"].count()
    )

    print(average.to_string())

    pivot = results_df.pivot(
        index="Category",
        columns="Model",
        values="MAPE (%)"
    )

    ax = pivot.plot(kind="bar", figsize=(12, 6), rot=0)
    ax.set_ylabel("MAPE (%)")
    ax.set_title("Forecast Error Comparison (Lower is Better)")
    ax.axhline(
        y=20, color="green", linestyle="--",
        label="Good threshold (20%)"
    )
    ax.axhline(
        y=30, color="orange", linestyle="--",
        label="Acceptable threshold (30%)"
    )
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.1),
        ncol=3
    )

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "mape_comparison.png", dpi=150)

    if SHOW_PLOTS:
        plt.show()

    plt.close()

    print(
        f"\nSaved results, the full list of ARIMA settings tried, "
        f"and plots in: {OUTPUT_DIR}"
    )


if __name__ == "__main__":
    main()