"""
Tuned ARIMA only - Crop Requests
================================

A separate Tuned ARIMA run. It is NOT a new five-model comparison: Naive,
ARIMA(1,1,1), Holt and XGBoost are not run here.

The Tuned ARIMA logic is taken unchanged from the five-model script
(forecast_models_crop_requests.py).

Input (created by the Cleaning Code, never changed by this script):
    backend/data/crop_requests_grouped.csv      columns: crop, year, requests
    "Leafy Vegetables" is already the SUM of the six leafy crops. This script
    does not group anything.

Tuned ARIMA methodology (unchanged)
-----------------------------------
* 20 candidate orders (p, d, q): p, d, q from 0 to 3 with p + d + q <= 3.
* Expanding-window, one-step-ahead walk-forward validation.
  The first 4 observations of each crop are the initial training window and
  every later year is a test year.
* At every test year the order is chosen again, using ONLY the years before
  the test year (the test year's value is never used for tuning):
      - fit each order on history[:-2], forecast the next known year,
      - add that actual year, refit, forecast the last known year,
      - the order with the lowest MAE over these 2 validation forecasts wins.
  A candidate is skipped if it cannot be fitted or if one of its validation
  forecasts is not finite or is negative.
  Ties: smaller p+d+q first, then the smaller order (p, then d, then q).
* Needs at least 6 known years (4 to fit + 2 to validate). With fewer, the
  test year is marked "not_eligible": no forecast is made and nothing is
  replaced by another model.
* If no candidate order works, the forecast is marked "failed" (left empty).
* A negative forecast is clipped to 0 and recorded (clipped_to_zero = True;
  the forecast before clipping is kept in raw_forecast).

Detailed candidate results (additional output, nothing above changes)
---------------------------------------------------------------------
tune_arima_order() still returns only the best order. A second function,
record_candidates(), repeats the same validation arithmetic for every one of the
20 candidates and writes one row per candidate to tuned_arima_all_candidates.csv.
For every eligible test year the recorded selection (order, validation MAE,
number of valid candidates) is compared with what tune_arima_order() chose in
the forecasting run. The script stops with an error if they ever differ, so the
detailed file can never disagree with the forecasts. The forecasting rows,
selected orders and all other CSV files are produced exactly as before.

Metrics: MAE (primary), RMSE and WAPE, calculated only over the test years
where Tuned ARIMA produced a forecast.

Output folder (new; previous results are never overwritten):
    tuned_arima_only_crop_requests_results/
        tuned_arima_predictions.csv       every test year of every crop
        tuned_arima_summary_by_crop.csv   forecasts, MAE, RMSE, WAPE, orders
        tuned_arima_coverage.csv          eligible / not eligible / failed
        tuned_arima_all_candidates.csv    NEW: all 20 candidate orders for every
                                          eligible crop and test year (validation
                                          MAE, successful / failed, failure reason)
        tuned_arima_consistency_check.csv only if the previous Tuned ARIMA
                                          results file is found (read-only)
        charts/                           forecast vs actual for each crop

Input checks (the script stops with an error if one fails)
----------------------------------------------------------
* 19 crops, including one grouped "Leafy Vegetables" series
* none of the six original leafy crop names appears separately
* Leafy Vegetables covers 2018-2024
* no duplicate crop-year records, every crop has consecutive years

Install:  pip install pandas numpy scikit-learn statsmodels matplotlib
Run (from the backend folder):
    python forecasting/tuned_arima_only_crop_requests.py
"""

import warnings
warnings.filterwarnings("ignore")

from pathlib import Path
import re

import numpy as np
import pandas as pd

from statsmodels.tsa.arima.model import ARIMA
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error
)


# ============================================================
# 1. SETTINGS
# ============================================================

HERE = Path(__file__).resolve().parent

# Same location as the five-model script. The second path is a convenience
# if the CSV is saved next to this script.
DATA_CANDIDATES = [
    HERE.parent / "data" / "crop_requests_grouped.csv",
    HERE / "crop_requests_grouped.csv",
]

OUTPUT_DIR = HERE / "tuned_arima_only_crop_requests_results"
CHARTS_DIR = OUTPUT_DIR / "charts"

# Earlier Tuned ARIMA results (read only, used for the consistency check).
PREVIOUS_RESULTS_PATH = (
    HERE
    / "model_comparison_dataset2_grouped_tuned_arima"
    / "tuned_arima_selected_orders.csv"
)

MIN_TRAIN_YEARS = 4

# Tuned ARIMA settings (unchanged).
# 20 candidate orders: p, d, q in 0..3 with p + d + q <= 3.
ARIMA_ORDERS = [
    (p, d, q)
    for p in range(4)
    for d in range(4)
    for q in range(4)
    if p + d + q <= 3
]

TUNED_VALIDATION_STEPS = 2
TUNED_MIN_HISTORY = 6   # 4 years to fit + 2 years to validate

SHOW_PLOTS = False      # True opens a window for every chart

# Input checks.
EXPECTED_N_CROPS = 19
LEAFY_NAME = "Leafy Vegetables"
EXPECTED_LEAFY_YEARS = (2018, 2024)
ORIGINAL_LEAFY_NAMES = [
    "خس",       # Lettuce
    "جرجير",    # Arugula
    "ملوخية",   # Molokhia
    "بقدونس",   # Parsley
    "نعناع",    # Mint
    "كراث",     # Leek
]


# ============================================================
# 2. LOAD AND VALIDATE DATA
# ============================================================

def validate_input(df):
    """Stop with a clear error if the input is not the grouped dataset."""

    checks = []

    # 1) The six original leafy crops must not appear separately.
    still_there = sorted(set(df["crop"]) & set(ORIGINAL_LEAFY_NAMES))

    if still_there:
        raise ValueError(
            f"The input still contains the original leafy crops: {still_there}. "
            "This looks like the ungrouped file. Use crop_requests_grouped.csv."
        )

    checks.append("None of the six original leafy crop names appears separately")

    # 2) The grouped crop must exist.
    if LEAFY_NAME not in set(df["crop"]):
        raise ValueError(f"'{LEAFY_NAME}' was not found in the input.")

    checks.append(f"'{LEAFY_NAME}' exists as one grouped series")

    # 3) 19 crops.
    n_crops = df["crop"].nunique()

    if n_crops != EXPECTED_N_CROPS:
        raise ValueError(
            f"Expected {EXPECTED_N_CROPS} crops, found {n_crops}."
        )

    checks.append(f"{n_crops} crops in total (including {LEAFY_NAME})")

    # 4) No duplicate crop-year records.
    duplicated = df[df.duplicated(["crop", "year"], keep=False)]

    if not duplicated.empty:
        raise ValueError(
            "Duplicate crop-year records found:\n"
            + duplicated.sort_values(["crop", "year"]).head(10).to_string(index=False)
        )

    checks.append("No duplicate crop-year records")

    # 5) Every crop must have consecutive years.
    for crop, group in df.groupby("crop"):

        years = sorted(group["year"].tolist())

        expected = list(range(years[0], years[-1] + 1))

        if years != expected:
            raise ValueError(
                f"Non-consecutive years for crop {crop!r}: {years}"
            )

    checks.append("Every crop has consecutive years")

    # 6) Leafy Vegetables must cover 2018-2024.
    leafy_years = sorted(df.loc[df["crop"] == LEAFY_NAME, "year"].tolist())

    first, last = EXPECTED_LEAFY_YEARS

    if leafy_years != list(range(first, last + 1)):
        raise ValueError(
            f"{LEAFY_NAME} should cover {first}-{last}, found {leafy_years}."
        )

    checks.append(f"{LEAFY_NAME} covers {first}-{last}")

    return checks


def find_data_path():

    for path in DATA_CANDIDATES:
        if path.exists():
            return path

    raise FileNotFoundError(
        "crop_requests_grouped.csv was not found. Looked in:\n  "
        + "\n  ".join(str(p) for p in DATA_CANDIDATES)
    )


def load_data():

    data_path = find_data_path()

    print(f"Input file: {data_path}")

    df = pd.read_csv(data_path, encoding="utf-8-sig")

    required_columns = ["year", "crop", "requests"]

    for column in required_columns:
        if column not in df.columns:
            raise ValueError(f"Missing required column: {column}")

    df = df[required_columns].copy()

    df["crop"] = df["crop"].astype("string").str.strip()
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["requests"] = pd.to_numeric(df["requests"], errors="coerce")

    invalid = df[
        df["crop"].isna()
        | (df["crop"] == "")
        | df["year"].isna()
        | df["requests"].isna()
    ]

    if not invalid.empty:
        raise ValueError(
            f"{len(invalid)} row(s) have a missing or non-numeric value:\n"
            + invalid.head(10).to_string()
        )

    if not np.all(df["year"] == np.floor(df["year"])):
        raise ValueError("The year column contains non-integer values.")

    if (df["requests"] < 0).any():
        raise ValueError("Request counts cannot be negative.")

    df["crop"] = df["crop"].astype(str)
    df["year"] = df["year"].astype(int)

    checks = validate_input(df)

    print("\nInput checks passed:")
    for text in checks:
        print(f"  [OK] {text}")

    # One chronological time series per crop.
    crop_series = {}

    for crop in sorted(df["crop"].unique()):

        crop_data = df[df["crop"] == crop].sort_values("year")

        series = crop_data.set_index("year")["requests"]
        series.index = series.index.astype(int)

        crop_series[crop] = series.astype(float)

    leafy = crop_series[LEAFY_NAME]

    print(
        f"\nTotal crops: {len(crop_series)} | Total observations: {len(df)}"
    )
    print(
        f"{LEAFY_NAME}: years {int(leafy.index.min())}-"
        f"{int(leafy.index.max())}, values "
        f"{[int(v) for v in leafy.values]}"
    )

    return crop_series


# ============================================================
# 3. TUNED ARIMA (logic unchanged)
# ============================================================

def arima_forecast(history, order=(1, 1, 1)):
    """
    ARIMA with the given order, one step ahead.
    """

    model = ARIMA(
        np.asarray(history, dtype=float),
        order=order
    ).fit()

    forecast = model.forecast(steps=1)

    return float(np.asarray(forecast)[0])


def tune_arima_order(history):
    """
    Choose the ARIMA order using ONLY the history it is given.

    `history` already contains only the years BEFORE the test year, so the
    test value can never influence the choice.

    Two chronological one-step-ahead validation forecasts are made inside
    the history:
        fold 1: fit on history[:-2], forecast the next known year
        fold 2: add that actual year, refit, forecast the last known year
    MAE over the two forecasts is the selection metric.

    A candidate order is skipped if it cannot be fitted, or if one of its
    validation forecasts is not finite or is negative.

    Returns: best order, its validation MAE, number of candidates that worked.
    """

    history = np.asarray(history, dtype=float)

    if len(history) < TUNED_MIN_HISTORY:
        raise ValueError(
            f"Tuned ARIMA needs at least {TUNED_MIN_HISTORY} known "
            f"observations; history has {len(history)}."
        )

    fit_part = history[:-TUNED_VALIDATION_STEPS]
    validation_actuals = history[-TUNED_VALIDATION_STEPS:]

    scores = []

    for order in ARIMA_ORDERS:

        try:
            fold_history = fit_part.copy()
            fold_errors = []

            for actual in validation_actuals:

                prediction = arima_forecast(fold_history, order=order)

                if not np.isfinite(prediction) or prediction < 0:
                    raise ValueError("Invalid or negative validation forecast.")

                fold_errors.append(abs(float(actual) - prediction))

                # The actual value (never a forecast) joins the fit data.
                fold_history = np.append(fold_history, float(actual))

            scores.append((float(np.mean(fold_errors)), sum(order), order))

        except Exception:
            continue

    if not scores:
        raise ValueError(
            "No ARIMA candidate order passed both validation forecasts."
        )

    # Lowest validation MAE; ties -> smaller p+d+q, then smaller order.
    scores.sort(key=lambda row: (row[0], row[1], row[2]))

    best_mae, _, best_order = scores[0]

    return best_order, best_mae, len(scores)


def forecast_tuned_arima(history):
    """
    One Tuned ARIMA forecast.

    * If it fails, the forecast is EMPTY (NaN) and the reason is recorded.
      It is NOT replaced by another model.
    * A negative forecast is clipped to 0 and flagged (clipped_to_zero).
    * The selected order is returned even if the final fit fails afterwards.
    """

    info = {
        "selected_order": "",
        "validation_mae": np.nan,
        "n_valid_candidates": np.nan,
    }

    try:

        order, validation_mae, n_valid = tune_arima_order(history)

        info["selected_order"] = str(order)
        info["validation_mae"] = validation_mae
        info["n_valid_candidates"] = n_valid

        raw = arima_forecast(history, order=order)

        if not np.isfinite(raw):
            raise ValueError("Model returned a non-finite forecast.")

    except Exception as exc:

        return {
            "prediction": np.nan,
            "raw_forecast": np.nan,
            "failed": True,
            "failure_reason": f"{type(exc).__name__}: {exc}",
            "clipped_to_zero": False,
            **info,
        }

    return {
        "prediction": max(0.0, float(raw)),
        "raw_forecast": float(raw),
        "failed": False,
        "failure_reason": "",
        "clipped_to_zero": bool(raw < 0),
        **info,
    }


# ============================================================
# 3b. DETAILED RECORD OF ALL 20 CANDIDATES (additional output)
# ============================================================
#
# Nothing in this section is used to choose an order or to make a forecast.
# It repeats the validation arithmetic of tune_arima_order() for every
# candidate and keeps the result, so it can be reported. Every record is then
# checked against the order that tune_arima_order() actually selected.

def record_candidates(crop, test_year, history, history_years):
    """
    All 20 candidate orders for ONE crop and ONE test year, using only the
    known years before the test year (the test value is never used).

    Returns one dictionary per candidate order.
    """

    history = np.asarray(history, dtype=float)

    fit_part = history[:-TUNED_VALIDATION_STEPS]
    validation_actuals = history[-TUNED_VALIDATION_STEPS:]
    validation_years = [int(y) for y in history_years[-TUNED_VALIDATION_STEPS:]]

    records = []

    for order in ARIMA_ORDERS:

        record = {
            "crop": crop,
            "test_year": int(test_year),
            "known_years": len(history),
            "training_start_year": int(history_years[0]),
            "training_end_year": int(history_years[-1]),
            "validation_years": ", ".join(str(y) for y in validation_years),
            "order": f"({order[0]},{order[1]},{order[2]})",
            "p": order[0],
            "d": order[1],
            "q": order[2],
            "evaluation_status": "successful",
            "failure_reason": "",
            "validation_mae": np.nan,
        }

        for k in (1, 2):
            record[f"validation_year_{k}"] = validation_years[k - 1]
            record[f"validation_actual_{k}"] = float(validation_actuals[k - 1])
            record[f"validation_forecast_{k}"] = np.nan
            record[f"validation_abs_error_{k}"] = np.nan

        try:
            fold_history = fit_part.copy()
            fold_errors = []

            for k, actual in enumerate(validation_actuals, start=1):

                prediction = arima_forecast(fold_history, order=order)

                record[f"validation_forecast_{k}"] = prediction

                if not np.isfinite(prediction) or prediction < 0:
                    raise ValueError("Invalid or negative validation forecast.")

                error = abs(float(actual) - prediction)

                record[f"validation_abs_error_{k}"] = error

                fold_errors.append(error)

                # The actual value (never a forecast) joins the fit data.
                fold_history = np.append(fold_history, float(actual))

            record["validation_mae"] = float(np.mean(fold_errors))

        except Exception as exc:

            record["evaluation_status"] = "failed"
            record["failure_reason"] = f"{type(exc).__name__}: {exc}"
            record["validation_mae"] = np.nan

        records.append(record)

    # Same ranking rule as tune_arima_order(): lowest validation MAE; ties ->
    # smaller p+d+q, then smaller order.
    ok = [r for r in records if r["evaluation_status"] == "successful"]

    ok.sort(key=lambda r: (r["validation_mae"], r["p"] + r["d"] + r["q"],
                           (r["p"], r["d"], r["q"])))

    for rank, r in enumerate(ok, start=1):
        r["rank_among_successful"] = rank

    for r in records:
        r.setdefault("rank_among_successful", np.nan)
        r["selected"] = bool(ok) and r is ok[0]
        r["same_mae_as_selected"] = (
            bool(ok) and r is not ok[0]
            and r["evaluation_status"] == "successful"
            and r["validation_mae"] == ok[0]["validation_mae"]
        )

    return records


def check_candidates_against_forecast(candidate_rows, forecast_row):
    """
    The recorded selection must equal what tune_arima_order() chose.
    Raises an error if it does not.
    """

    ok = [r for r in candidate_rows if r["evaluation_status"] == "successful"]

    selected = next((r for r in candidate_rows if r["selected"]), None)

    crop, year = forecast_row["crop"], forecast_row["test_year"]

    if forecast_row["selected_order"] == "":
        # tune_arima_order() found no working candidate.
        if ok:
            raise RuntimeError(
                f"Check failed for {crop} {year}: candidates worked here but "
                "the forecasting run found none."
            )
        return

    order = (selected["p"], selected["d"], selected["q"]) if selected else None

    same = (
        selected is not None
        and forecast_row["selected_order"] == str(order)
        and abs(forecast_row["validation_mae"] - selected["validation_mae"]) <= 1e-12
        and int(forecast_row["n_valid_candidates"]) == len(ok)
    )

    if not same:
        raise RuntimeError(
            f"Check failed for {crop} {year}: the recorded candidates do not "
            "reproduce the order selected by tune_arima_order()."
        )


# ============================================================
# 4. METRICS (MAE is the primary metric)
# ============================================================

def calculate_metrics(actuals, predictions):

    actuals = np.asarray(actuals, dtype=float)
    predictions = np.asarray(predictions, dtype=float)

    mae = mean_absolute_error(actuals, predictions)

    rmse = np.sqrt(mean_squared_error(actuals, predictions))

    total_actual = float(np.sum(np.abs(actuals)))

    wape = (
        float(np.sum(np.abs(actuals - predictions)) / total_actual * 100)
        if total_actual > 0
        else np.nan
    )

    return {"MAE": mae, "RMSE": rmse, "WAPE": wape}


# ============================================================
# 5. WALK-FORWARD VALIDATION FOR ONE CROP
# ============================================================

def walk_forward_tuned_arima(crop, series):
    """
    Expanding-window, one-step-ahead walk-forward validation (unchanged).

    1. Start with the first MIN_TRAIN_YEARS observations.
    2. Predict the next year using only the earlier years.
    3. Add the actual observation to the history.
    4. Repeat until the end of the crop's data.

    With fewer than TUNED_MIN_HISTORY known years the test year is marked
    "not_eligible": no forecast is made and nothing replaces it.
    Returns one row per test year.
    """

    values = series.values.astype(float)
    years = series.index.to_numpy(dtype=int)

    rows = []

    for i in range(MIN_TRAIN_YEARS, len(series)):

        # Only data BEFORE the test year (actual values, never forecasts).
        history = list(values[:i])

        actual = float(values[i])

        not_eligible_reason = ""

        if len(history) < TUNED_MIN_HISTORY:

            not_eligible_reason = (
                f"Needs {TUNED_MIN_HISTORY} known years "
                f"({TUNED_MIN_HISTORY - TUNED_VALIDATION_STEPS} to fit + "
                f"{TUNED_VALIDATION_STEPS} to validate); only "
                f"{len(history)} available."
            )

            result = {
                "prediction": np.nan,
                "raw_forecast": np.nan,
                "failed": False,
                "failure_reason": "",
                "clipped_to_zero": False,
                "selected_order": "",
                "validation_mae": np.nan,
                "n_valid_candidates": np.nan,
            }

        else:
            result = forecast_tuned_arima(history)

        prediction = result["prediction"]

        if not_eligible_reason:
            status = "not_eligible"
        elif result["failed"]:
            status = "failed"
        else:
            status = "forecast"

        rows.append({
            "crop": crop,
            "test_year": int(years[i]),
            "actual": actual,
            "prediction": prediction,
            "raw_forecast": result["raw_forecast"],
            "abs_error": (
                abs(actual - prediction)
                if np.isfinite(prediction) else np.nan
            ),
            "status": status,
            "selected_order": result["selected_order"],
            "validation_mae": result["validation_mae"],
            "n_valid_candidates": result["n_valid_candidates"],
            "clipped_to_zero": result["clipped_to_zero"],
            "failure_reason": result["failure_reason"],
            "not_eligible_reason": not_eligible_reason,
            "n_training_observations": len(history),
            "training_start_year": int(years[0]),
            "training_end_year": int(years[i - 1]),
        })

    return rows


def run_all_crops(crop_series):
    """
    Returns (predictions, all candidate results).
    The predictions are produced exactly as before; the candidate results are
    an additional output.
    """

    rows = []
    candidate_rows = []

    for crop, series in crop_series.items():

        print("\n" + "=" * 60)
        print(f"CROP: {crop}")
        print("=" * 60)

        if len(series) <= MIN_TRAIN_YEARS:
            print(
                f"Skipped: only {len(series)} observations. "
                f"At least {MIN_TRAIN_YEARS + 1} are needed."
            )
            continue

        crop_rows = walk_forward_tuned_arima(crop, series)

        rows.extend(crop_rows)

        # Additional output: all 20 candidates for every eligible test year.
        crop_years = series.index.to_numpy(dtype=int)

        crop_values = series.values.astype(float)

        for forecast_row in crop_rows:

            if forecast_row["status"] == "not_eligible":
                continue

            i = int(np.where(crop_years == forecast_row["test_year"])[0][0])

            records = record_candidates(
                crop, forecast_row["test_year"],
                crop_values[:i], crop_years[:i],
            )

            check_candidates_against_forecast(records, forecast_row)

            candidate_rows.extend(records)

        made = [r for r in crop_rows if np.isfinite(r["prediction"])]

        print(f"Test years: {[r['test_year'] for r in crop_rows]}")
        print(f"Actuals:    {[r['actual'] for r in crop_rows]}")
        print(f"Predictions: {np.round([r['prediction'] for r in crop_rows], 2)}")

        orders = [r["selected_order"] for r in crop_rows if r["selected_order"]]

        print(f"Selected orders: {orders if orders else 'none'}")

        if made:
            print(f"MAE: {np.mean([r['abs_error'] for r in made]):.2f}")

        n_ne = sum(r["status"] == "not_eligible" for r in crop_rows)
        n_failed = sum(r["status"] == "failed" for r in crop_rows)

        if n_ne:
            print(f"NOT ELIGIBLE (fewer than {TUNED_MIN_HISTORY} known years): {n_ne}")

        if n_failed:
            print(f"FAILED forecasts (left empty): {n_failed}")

    return pd.DataFrame(rows), pd.DataFrame(candidate_rows)


# ============================================================
# 6. SUMMARY AND COVERAGE TABLES
# ============================================================

def format_orders_by_year(group):

    made = group[group["selected_order"] != ""].sort_values("test_year")

    return "; ".join(
        f"{int(r.test_year)}: {r.selected_order}" for r in made.itertuples()
    )


def most_frequent_orders(group):

    orders = group.loc[group["selected_order"] != "", "selected_order"]

    if orders.empty:
        return ""

    counts = orders.value_counts()

    top = counts[counts == counts.max()].index.tolist()

    text = " / ".join(sorted(top))

    return f"{text} (x{int(counts.max())})"


def create_summary_by_crop(predictions_df):

    rows = []

    for crop in sorted(predictions_df["crop"].unique()):

        group = predictions_df[predictions_df["crop"] == crop]

        made = group[group["status"] == "forecast"]

        row = {
            "Crop": crop,
            "Test years": len(group),
            "Forecasts": len(made),
            "MAE": np.nan,
            "RMSE": np.nan,
            "WAPE (%)": np.nan,
            "Clipped to 0": int(made["clipped_to_zero"].sum()),
            "Selected orders (by year)": format_orders_by_year(group),
            "Most frequent selected order": most_frequent_orders(group),
        }

        if len(made):
            metrics = calculate_metrics(made["actual"], made["prediction"])
            row["MAE"] = metrics["MAE"]
            row["RMSE"] = metrics["RMSE"]
            row["WAPE (%)"] = metrics["WAPE"]

        rows.append(row)

    # All crops pooled over every Tuned ARIMA forecast.
    made_all = predictions_df[predictions_df["status"] == "forecast"]

    pooled = {
        "Crop": "ALL CROPS (pooled)",
        "Test years": len(predictions_df),
        "Forecasts": len(made_all),
        "MAE": np.nan,
        "RMSE": np.nan,
        "WAPE (%)": np.nan,
        "Clipped to 0": int(made_all["clipped_to_zero"].sum()),
        "Selected orders (by year)": "",
        "Most frequent selected order": most_frequent_orders(predictions_df),
    }

    if len(made_all):
        metrics = calculate_metrics(made_all["actual"], made_all["prediction"])
        pooled["MAE"] = metrics["MAE"]
        pooled["RMSE"] = metrics["RMSE"]
        pooled["WAPE (%)"] = metrics["WAPE"]

    rows.append(pooled)

    return pd.DataFrame(rows)


def create_coverage(predictions_df):
    """
    Eligible = the test year had at least 6 known years, so Tuned ARIMA was
    run. Eligible forecasts are either produced or failed.
    """

    rows = []

    def coverage_row(name, group):

        n_not_eligible = int((group["status"] == "not_eligible").sum())
        n_failed = int((group["status"] == "failed").sum())
        n_produced = int((group["status"] == "forecast").sum())

        return {
            "Crop": name,
            "Test years": len(group),
            "Eligible forecasts": n_produced + n_failed,
            "Forecasts produced": n_produced,
            "Failed forecasts": n_failed,
            "Not eligible forecasts": n_not_eligible,
        }

    for crop in sorted(predictions_df["crop"].unique()):
        rows.append(coverage_row(crop, predictions_df[predictions_df["crop"] == crop]))

    rows.append(coverage_row("ALL CROPS", predictions_df))

    return pd.DataFrame(rows)


# ============================================================
# 7. CONSISTENCY CHECK WITH THE PREVIOUS TUNED ARIMA RESULTS
# ============================================================

def compare_with_previous(predictions_df, tolerance=1e-6):
    """
    Read-only comparison with the earlier Tuned ARIMA results (the file
    tuned_arima_selected_orders.csv written by the five-model script).
    The previous file is never changed.
    """

    if not PREVIOUS_RESULTS_PATH.exists():
        print(
            "\nConsistency check skipped: the previous results file was not "
            f"found:\n  {PREVIOUS_RESULTS_PATH}"
        )
        return None

    previous = pd.read_csv(PREVIOUS_RESULTS_PATH, encoding="utf-8-sig")

    previous = previous[previous["status"] == "forecast"].copy()

    new = predictions_df[predictions_df["status"] == "forecast"].copy()

    merged = previous.merge(
        new,
        left_on=["crop", "year"],
        right_on=["crop", "test_year"],
        how="outer",
        suffixes=("_previous", "_new"),
        indicator=True,
    )

    def close(a, b):
        return (a - b).abs() <= tolerance

    both = merged["_merge"] == "both"

    merged["same_crop_year_set"] = both
    merged["same_actual"] = both & close(merged["actual_previous"], merged["actual_new"])
    merged["same_selected_order"] = both & (
        merged["selected_order_previous"] == merged["selected_order_new"]
    )
    merged["same_prediction"] = both & close(
        merged["prediction_previous"], merged["prediction_new"]
    )
    merged["same_validation_mae"] = both & close(
        merged["validation_mae_previous"], merged["validation_mae_new"]
    )
    merged["same_training_observations"] = both & (
        merged["n_training_observations_previous"] == merged["n_training_observations_new"]
    )

    flags = [
        "same_crop_year_set", "same_actual", "same_selected_order",
        "same_prediction", "same_validation_mae", "same_training_observations",
    ]

    merged["all_identical"] = merged[flags].all(axis=1)

    merged["crop_year_only_in"] = merged["_merge"].map({
        "left_only": "previous results only",
        "right_only": "this run only",
        "both": "",
    })

    check = merged[[
        "crop", "year", "test_year", "crop_year_only_in",
        "actual_previous", "actual_new",
        "selected_order_previous", "selected_order_new",
        "prediction_previous", "prediction_new",
        "validation_mae_previous", "validation_mae_new",
        *flags, "all_identical",
    ]].copy()

    check["year"] = check["year"].fillna(check["test_year"])
    check = check.drop(columns=["test_year"]).rename(columns={"year": "test_year"})
    check = check.sort_values(["crop", "test_year"]).reset_index(drop=True)

    n_rows = len(check)
    n_same = int(check["all_identical"].sum())

    print("\n" + "=" * 70)
    print("CONSISTENCY CHECK WITH THE PREVIOUS TUNED ARIMA RESULTS")
    print("=" * 70)
    print(f"Previous results file: {PREVIOUS_RESULTS_PATH}")
    print(f"Forecasts compared: {n_rows}")
    print(f"Identical (order, forecast, validation MAE, actual): {n_same}")

    for flag in flags:
        print(f"  {flag}: {int(check[flag].sum())} of {n_rows}")

    if n_same == n_rows:
        print("RESULT: this run matches the previous Tuned ARIMA results.")
    else:
        print(
            "RESULT: differences found. See tuned_arima_consistency_check.csv "
            "(rows where all_identical is False)."
        )

    return check


# ============================================================
# 8. CHARTS: FORECAST VS ACTUAL FOR EACH CROP
# ============================================================

def plot_crop_charts(crop_series, predictions_df):

    import matplotlib

    if not SHOW_PLOTS:
        matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    for crop, series in crop_series.items():

        group = predictions_df[predictions_df["crop"] == crop]

        if group.empty:
            continue

        made = group[group["status"] == "forecast"].sort_values("test_year")

        fig, ax = plt.subplots(figsize=(11, 6))

        ax.plot(
            series.index,
            series.values,
            label="Actual",
            marker="o",
            color="green",
            linewidth=2.5,
            markersize=7,
        )

        if not made.empty:

            mae = made["abs_error"].mean()

            ax.plot(
                made["test_year"],
                made["prediction"],
                label=f"Tuned ARIMA (MAE={mae:.2f}, n={len(made)})",
                linestyle="--",
                marker="P",
                color="blue",
                linewidth=1.8,
            )

            # Show the order chosen at each step (and mark clipped forecasts).
            for r in made.itertuples():

                text = r.selected_order

                if r.clipped_to_zero:
                    text += " (clipped to 0)"

                ax.annotate(
                    text,
                    (r.test_year, r.prediction),
                    textcoords="offset points",
                    xytext=(0, 10),
                    ha="center",
                    fontsize=9,
                    color="blue",
                )

        else:

            ax.text(
                0.5, 0.92,
                f"No Tuned ARIMA forecast: it needs {TUNED_MIN_HISTORY} known "
                "years and this crop's test years have fewer.",
                transform=ax.transAxes,
                ha="center",
                fontsize=10,
                color="firebrick",
            )

        # Not-eligible test years are shown as grey ticks on the x axis.
        not_eligible = group[group["status"] == "not_eligible"]

        for year in not_eligible["test_year"]:
            ax.axvspan(year - 0.5, year + 0.5, color="lightgray", alpha=0.35)

        if not not_eligible.empty:
            ax.plot([], [], color="lightgray", linewidth=8, alpha=0.6,
                    label="Test year not eligible for Tuned ARIMA")

        ax.axvline(
            x=series.index[MIN_TRAIN_YEARS],
            color="black",
            linestyle=":",
            alpha=0.6,
            label="Forecast start",
        )

        ax.set_title(f"Tuned ARIMA, forecast vs actual - {crop}", fontsize=14)
        ax.set_xlabel("Year")
        ax.set_ylabel("Number of Requests")
        ax.set_xticks(list(series.index))
        ax.legend(loc="best")
        ax.grid(True, alpha=0.3)

        plt.tight_layout()

        safe_name = re.sub(r'[\\/*?:"<>|]', "_", str(crop))

        plt.savefig(CHARTS_DIR / f"tuned_arima_{safe_name}.png", dpi=150)

        if SHOW_PLOTS:
            plt.show()

        plt.close()

    print("\nForecast vs. actual charts saved.")


# ============================================================
# 9. SAVE RESULTS
# ============================================================

def save_csv(df, name):

    df.to_csv(OUTPUT_DIR / name, index=False, encoding="utf-8-sig")

    print(f"- {name}")


# ============================================================
# 10. MAIN
# ============================================================

def main():

    # Never write into the folder of the previous results.
    if OUTPUT_DIR.resolve() == PREVIOUS_RESULTS_PATH.parent.resolve():
        raise ValueError("The output folder must differ from the previous results folder.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    print("CROP REQUESTS - TUNED ARIMA ONLY, EXPANDING-WINDOW WALK-FORWARD")
    print("=" * 70)
    print(f"Output folder: {OUTPUT_DIR}")
    print(f"Initial training observations: {MIN_TRAIN_YEARS}")
    print(
        f"Tuned ARIMA: {len(ARIMA_ORDERS)} candidate orders, "
        f"{TUNED_VALIDATION_STEPS} validation observations, "
        f"needs {TUNED_MIN_HISTORY} known years"
    )
    print("=" * 70)

    crop_series = load_data()

    predictions_df, candidates_df = run_all_crops(crop_series)

    if predictions_df.empty:
        print("\nNo test years were generated.")
        return

    summary = create_summary_by_crop(predictions_df)
    coverage = create_coverage(predictions_df)

    total = coverage[coverage["Crop"] == "ALL CROPS"].iloc[0]
    pooled = summary[summary["Crop"] == "ALL CROPS (pooled)"].iloc[0]

    print("\n" + "=" * 70)
    print("COVERAGE")
    print("=" * 70)
    print(coverage.to_string(index=False))

    print("\n" + "=" * 70)
    print("SUMMARY BY CROP (MAE is the primary metric)")
    print("=" * 70)
    print(summary.drop(columns=["Selected orders (by year)"]).round(2).to_string(index=False))

    print(
        f"\nTuned ARIMA forecasts: {int(total['Forecasts produced'])} "
        f"(not eligible: {int(total['Not eligible forecasts'])}, "
        f"failed: {int(total['Failed forecasts'])}) | "
        f"pooled MAE {pooled['MAE']:.4f}, RMSE {pooled['RMSE']:.4f}, "
        f"WAPE {pooled['WAPE (%)']:.2f}%"
    )

    n_steps = int((predictions_df["status"] != "not_eligible").sum())

    if candidates_df.empty:
        candidates_df = pd.DataFrame(columns=["crop", "test_year", "order", "evaluation_status"])

    n_ok = int((candidates_df["evaluation_status"] == "successful").sum())
    n_bad = int((candidates_df["evaluation_status"] == "failed").sum())

    print(
        f"\nCandidate details: {len(candidates_df)} rows "
        f"({n_ok} successful, {n_bad} failed) for {n_steps} eligible test "
        f"years. The recorded selection equals tune_arima_order() at every one."
    )

    check = compare_with_previous(predictions_df)

    plot_crop_charts(crop_series, predictions_df)

    print("\nResults saved in:", OUTPUT_DIR)

    save_csv(predictions_df, "tuned_arima_predictions.csv")
    save_csv(summary, "tuned_arima_summary_by_crop.csv")
    save_csv(coverage, "tuned_arima_coverage.csv")
    save_csv(candidates_df, "tuned_arima_all_candidates.csv")

    if check is not None:
        save_csv(check, "tuned_arima_consistency_check.csv")

    print("\n" + "=" * 70)
    print("TUNED ARIMA ANALYSIS COMPLETED")
    print(f"Output folder: {OUTPUT_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()