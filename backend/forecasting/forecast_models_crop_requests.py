"""
Forecasting Code for Dataset 2 (Crop Requests) - FIVE MODELS (with Tuned ARIMA)
==============================================================================

Input (created by the Cleaning Code, clean_crop_requests.py):
    backend/data/crop_requests_grouped.csv      columns: crop, year, requests

This script does NOT group any crops and does NOT change the input file.
"ورقيات" is already one crop in the input file.

Models
------
Unchanged (same code and settings as the four-model script):
    Naive, ARIMA(1,1,1), Holt, XGBoost
New:
    Tuned ARIMA

Validation (unchanged): expanding-window, one-step-ahead expanding-window.
    The first 4 observations of each crop are the initial training window and
    every later year is a test point, predicted from the earlier years only.

Tuned ARIMA
-----------
* 8 candidate orders (p, d, q), with each of p, d, q restricted to 0 or 1.
* At EVERY expanding-window step the order is chosen again, using only the
  history available at that step (the years before the test year):
      - fit each order on history[:-2] and forecast the next known year,
      - add that actual year and forecast the last known year,
      - the order with the lowest MAE over these 2 validation forecasts wins
        (ties: smaller p+d+q, then smaller order).
  The test year itself is never used for tuning.
* Tuning needs 6 known years (4 to fit + 2 to validate). With fewer, the
  forecast is NOT produced and is NOT replaced by Naive: the row is marked
  "not_eligible" and the crop-year is left out of the five-model comparison.
* If no candidate order works, this is a genuine failure and Naive is used as fallback.

Metrics
-------
MAE is the primary evaluation metric. RMSE and WAPE are supplementary.
For crop-level model selection, Naive is the default. An alternative is selected
only when it has lower absolute error than Naive in a strict majority of the
comparable test years for that crop. Among qualifying alternatives, the lowest
MAE is selected. Crop-specific RMSE values for the selected models are saved for use in the
separate 2026 forecasting script. Prediction intervals are calculated there.

Fair comparison
---------------
* Finite negative forecasts are clipped to zero and individually recorded,
  including ARIMA internal-validation forecasts.
* Genuine model failures (fit errors or non-finite forecasts) use a Naive
  fallback, matching the Dataset 3 script. Failures and fallbacks are recorded.
* Tuned ARIMA not-eligible rows remain without a forecast; they are not failures.
* Because Tuned ARIMA needs 6 known years, it has fewer forecasts than the
  other models. The FIVE-MODEL comparison therefore uses only the crop-years
  where ALL five models produced a forecast (the shared set).
* Two four-model tables are also saved, so the effect of adding Tuned ARIMA
  can be seen: the four models on all their crop-years (the previous result)
  and the four models on the same shared set as the five-model table.
* Negative forecasts are clipped to 0 during tuning and testing. Every
  clipping event is saved with its crop, year, model, stage and original value.

Output folder (separate from the four-model results):
    model_comparison_dataset2_grouped_tuned_arima/

Input checks (the script stops with an error if one fails)
----------------------------------------------------------
* none of the six original leafy crop names is in the input
* "ورقيات" exists
* no duplicate crop-year records
* every crop has consecutive years
"""

import warnings
warnings.filterwarnings("ignore")

from pathlib import Path
import re

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import xgboost as xgb

from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error
)


# ============================================================
# 1. SETTINGS
# ============================================================

HERE = Path(__file__).resolve().parent

DATA_PATH = HERE.parent / "data" / "crop_requests_grouped.csv"

# New folder: the previous four-model results are never overwritten.
OUTPUT_DIR = HERE / "model_comparison_dataset2_grouped_tuned_arima"
CHARTS_DIR = OUTPUT_DIR / "charts"

MIN_TRAIN_YEARS = 4
N_LAGS = 3

SHOW_PLOTS = False   # True opens a window for every chart

# The four existing models (unchanged) and the new fifth model.
BASE_MODELS = ["Naive", "ARIMA", "Holt", "XGBoost"]
TUNED_NAME = "Tuned ARIMA"
MODELS = BASE_MODELS + [TUNED_NAME]

# Tuned ARIMA settings.
# Restricted candidate orders: p, d, q are each 0 or 1.
ARIMA_ORDERS = [
    (p, d, q)
    for p in range(2)
    for d in range(2)
    for q in range(2)
]

TUNED_VALIDATION_STEPS = 2
TUNED_MIN_HISTORY = 6   # 4 years to fit + 2 years to validate

COLORS = {
    "Naive": "gray",
    "ARIMA": "red",
    "Holt": "orange",
    "XGBoost": "purple",
    "Tuned ARIMA": "blue"
}

MARKERS = {
    "Naive": "x",
    "ARIMA": "s",
    "Holt": "^",
    "XGBoost": "D",
    "Tuned ARIMA": "P"
}

# Names used only to CHECK the input. The grouping itself is done
# in the Cleaning Code.
LEAFY_NAME = "ورقيات"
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

    # 1) The six original leafy crops must not appear.
    still_there = sorted(set(df["crop"]) & set(ORIGINAL_LEAFY_NAMES))

    if still_there:
        raise ValueError(
            f"The input still contains the original leafy crops: {still_there}. "
            "This looks like the ungrouped file. Run the Cleaning Code and use "
            "crop_requests_grouped.csv."
        )

    # 2) The grouped crop must exist.
    if LEAFY_NAME not in set(df["crop"]):
        raise ValueError(
            f"'{LEAFY_NAME}' was not found in the input. "
            "Run the Cleaning Code to create crop_requests_grouped.csv."
        )

    # 3) No duplicate crop-year records.
    duplicated = df[df.duplicated(["crop", "year"], keep=False)]

    if not duplicated.empty:
        raise ValueError(
            "Duplicate crop-year records found:\n"
            + duplicated.sort_values(["crop", "year"]).head(10).to_string(index=False)
        )

    # 4) Every crop must have consecutive years.
    for crop, group in df.groupby("crop"):

        years = sorted(group["year"].tolist())

        expected = list(range(years[0], years[-1] + 1))

        if years != expected:
            raise ValueError(
                f"Non-consecutive years for crop {crop!r}: {years}"
            )


def load_data():

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}\n"
            "Run the Cleaning Code first (clean_crop_requests.py)."
        )

    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")

    required_columns = ["year", "crop", "requests"]

    for column in required_columns:
        if column not in df.columns:
            raise ValueError(
                f"Missing required column: {column}"
            )

    df = df[required_columns].copy()

    df["crop"] = df["crop"].astype("string").str.strip()

    df["year"] = pd.to_numeric(
        df["year"], errors="coerce"
    )

    df["requests"] = pd.to_numeric(
        df["requests"], errors="coerce"
    )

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

    validate_input(df)

    # Create one chronological time series per crop.
    crop_series = {}

    for crop in sorted(df["crop"].unique()):

        crop_data = df[df["crop"] == crop].sort_values("year")

        series = crop_data.set_index("year")["requests"]

        series.index = series.index.astype(int)

        crop_series[crop] = series.astype(float)

    print("Data preview:")
    print(df.head())

    print(f"\nTotal crops: {len(crop_series)}")
    print(f"Total observations: {len(df)}")

    leafy = crop_series[LEAFY_NAME]

    print(
        f"\n{LEAFY_NAME}: years {int(leafy.index.min())}-"
        f"{int(leafy.index.max())}, values "
        f"{[int(v) for v in leafy.values]}"
    )

    return crop_series


# ============================================================
# 3. MODEL IMPLEMENTATIONS
# ============================================================
# Each function returns one number and RAISES an error if it fails.
# Failures are recorded in one place: forecast_one_model().

def naive_forecast(history):
    """
    Naive: repeat the last observed value.
    """
    return float(history[-1])


def arima_forecast(history, order=(1, 1, 1)):
    """
    ARIMA(1,1,1), one step ahead.
    """

    model = ARIMA(
        np.asarray(history, dtype=float),
        order=order
    ).fit()

    forecast = model.forecast(steps=1)

    return float(np.asarray(forecast)[0])


def holt_forecast(history):
    """
    Holt's linear trend, one step ahead.
    """

    model = ExponentialSmoothing(
        np.asarray(history, dtype=float),
        trend="add",
        seasonal=None
    ).fit()

    forecast = model.forecast(1)

    return float(np.asarray(forecast)[0])


def build_xgb_features(history, n_lags=3):
    """
    Create lag features for annual data.

    No month or quarter features are used
    because the dataset contains annual observations.
    """

    n = len(history)

    if n <= n_lags:
        return None, None, None

    X = []
    y = []

    for t in range(n_lags, n):

        row = [
            history[t - k]
            for k in range(1, n_lags + 1)
        ]

        X.append(row)
        y.append(history[t])

    # Features for the next observation.
    next_row = [
        history[-k]
        for k in range(1, n_lags + 1)
    ]

    return (
        np.array(X),
        np.array(y),
        np.array([next_row])
    )


def xgb_forecast(history, n_lags=3):
    """
    XGBoost one-step-ahead forecast using lag features.

    With 4 training years there is only 1 training row at the first test
    year, so the first forecast is limited by very little data.
    """

    X, y, X_next = build_xgb_features(
        history,
        n_lags=n_lags
    )

    if X is None:
        raise ValueError(
            f"XGBoost needs more than {n_lags} observations; "
            f"history has {len(history)}."
        )

    model = xgb.XGBRegressor(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.1,
        objective="reg:squarederror",
        random_state=42,
        verbosity=0
    )

    model.fit(X, y)

    prediction = model.predict(X_next)

    return float(prediction[0])


# ============================================================
# 3b. TUNED ARIMA (new fifth model)
# ============================================================

def record_clipped_forecast(
    raw_prediction,
    clipping_rows,
    crop,
    forecast_year,
    model_name,
    stage,
    validation_year=None,
    arima_order=""
):
    """
    Apply the non-negativity rule and record every finite negative forecast.

    `forecast_year` is the outer expanding-window test year. For internal ARIMA
    tuning, `validation_year` identifies the historical year being forecast.
    """
    prediction = float(raw_prediction)

    if not np.isfinite(prediction):
        raise ValueError("Model returned a non-finite forecast.")

    if prediction < 0:
        clipping_rows.append({
            "crop": crop,
            "forecast_year": int(forecast_year),
            "validation_year": (
                int(validation_year) if validation_year is not None else ""
            ),
            "model": model_name,
            "stage": stage,
            "arima_order": str(arima_order) if arima_order else "",
            "original_prediction": prediction,
            "corrected_prediction": 0.0,
        })
        return 0.0, True

    return prediction, False


def tune_arima_order(history, crop, forecast_year, history_years, clipping_rows):
    """
    Choose the ARIMA order using ONLY observations before forecast_year.

    Two chronological one-step-ahead validation forecasts are made inside
    the available history. Each negative validation prediction is clipped
    to zero and recorded before calculating validation MAE.

    The test-year actual value is never used for order selection.
    """
    history = np.asarray(history, dtype=float)
    history_years = np.asarray(history_years, dtype=int)

    if len(history) < TUNED_MIN_HISTORY:
        raise ValueError(
            f"Tuned ARIMA needs at least {TUNED_MIN_HISTORY} known "
            f"observations; history has {len(history)}."
        )

    fit_part = history[:-TUNED_VALIDATION_STEPS]
    validation_actuals = history[-TUNED_VALIDATION_STEPS:]
    validation_years = history_years[-TUNED_VALIDATION_STEPS:]

    scores = []

    for order in ARIMA_ORDERS:
        try:
            fold_history = fit_part.copy()
            fold_errors = []

            for actual, validation_year in zip(
                validation_actuals, validation_years
            ):
                raw_prediction = arima_forecast(fold_history, order=order)

                prediction, _ = record_clipped_forecast(
                    raw_prediction,
                    clipping_rows,
                    crop=crop,
                    forecast_year=forecast_year,
                    validation_year=validation_year,
                    model_name="Tuned ARIMA candidate",
                    stage="arima_tuning_validation",
                    arima_order=order,
                )

                fold_errors.append(abs(float(actual) - prediction))

                # Add the actual observation, never the forecast.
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


# ============================================================
# 3c. ONE FORECAST WITH ONE MODEL
# ============================================================

MODEL_FUNCTIONS = {
    "Naive": lambda h: naive_forecast(h),
    "ARIMA": lambda h: arima_forecast(h, order=(1, 1, 1)),
    "Holt": lambda h: holt_forecast(h),
    "XGBoost": lambda h: xgb_forecast(h, n_lags=N_LAGS),
}


def forecast_one_model(
    model_name,
    history,
    crop,
    forecast_year,
    history_years,
    clipping_rows,
    failure_rows
):
    """
    Produce one forecast.

    Finite negative predictions are clipped to zero and logged.
    Genuine failures use the last observed value (Naive fallback), and the
    failure is recorded. Tuned ARIMA is re-tuned using only prior years.
    """
    info = {
        "selected_order": "",
        "validation_mae": np.nan,
        "n_valid_candidates": np.nan,
    }

    try:
        if model_name == TUNED_NAME:
            order, validation_mae, n_valid = tune_arima_order(
                history,
                crop,
                forecast_year,
                history_years,
                clipping_rows,
            )

            info["selected_order"] = str(order)
            info["validation_mae"] = validation_mae
            info["n_valid_candidates"] = n_valid

            raw = arima_forecast(history, order=order)
        else:
            raw = MODEL_FUNCTIONS[model_name](history)

        prediction, clipped = record_clipped_forecast(
            raw,
            clipping_rows,
            crop=crop,
            forecast_year=forecast_year,
            model_name=model_name,
            stage="test_forecast",
            arima_order=info["selected_order"],
        )

        return {
            "prediction": prediction,
            "failed": False,
            "failure_reason": "",
            "fallback_used": False,
            "clipped_to_zero": clipped,
            **info,
        }

    except Exception as exc:
        # Match Dataset 3: Naive fallback is reserved for genuine failures.
        fallback_prediction = float(history[-1])

        failure_rows.append({
            "crop": crop,
            "year": int(forecast_year),
            "model": model_name,
            "failure_reason": f"{type(exc).__name__}: {exc}",
            "fallback": "Naive",
            "fallback_prediction": fallback_prediction,
        })

        return {
            "prediction": fallback_prediction,
            "failed": True,
            "failure_reason": f"{type(exc).__name__}: {exc}",
            "fallback_used": True,
            "clipped_to_zero": False,
            **info,
        }



# ============================================================
# 4. METRICS (MAE is the primary metric)
# ============================================================

def calculate_metrics(actuals, predictions):

    actuals = np.asarray(actuals, dtype=float)
    predictions = np.asarray(predictions, dtype=float)

    mae = mean_absolute_error(
        actuals,
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(actuals, predictions)
    )

    total_actual = float(np.sum(np.abs(actuals)))

    wape = (
        float(np.sum(np.abs(actuals - predictions)) / total_actual * 100)
        if total_actual > 0
        else np.nan
    )

    return {
        "MAE": mae,
        "RMSE": rmse,
        "WAPE": wape
    }


# ============================================================
# 5. expanding-window VALIDATION FOR ONE CROP
# ============================================================

def expanding_window_validation(
    crop,
    series,
    model_name,
    clipping_rows,
    failure_rows
):
    """
    Expanding-window expanding-window validation.

    Start with MIN_TRAIN_YEARS, forecast the next year using only earlier
    actual observations, then add the actual test-year value to history.

    Tuned ARIMA requires TUNED_MIN_HISTORY known years. If it is not eligible,
    no forecast is produced for that crop-year.
    """
    values = series.values.astype(float)
    years = series.index.to_numpy(dtype=int)
    rows = []

    for i in range(MIN_TRAIN_YEARS, len(series)):
        history = list(values[:i])
        history_years = years[:i]
        actual = float(values[i])
        forecast_year = int(years[i])

        not_eligible_reason = ""

        if model_name == TUNED_NAME and len(history) < TUNED_MIN_HISTORY:
            not_eligible_reason = (
                f"Needs {TUNED_MIN_HISTORY} known years "
                f"({TUNED_MIN_HISTORY - TUNED_VALIDATION_STEPS} to fit + "
                f"{TUNED_VALIDATION_STEPS} to validate); only "
                f"{len(history)} available."
            )

            result = {
                "prediction": np.nan,
                "failed": False,
                "failure_reason": "",
                "fallback_used": False,
                "clipped_to_zero": False,
                "selected_order": "",
                "validation_mae": np.nan,
                "n_valid_candidates": np.nan,
            }
        else:
            result = forecast_one_model(
                model_name,
                history,
                crop,
                forecast_year,
                history_years,
                clipping_rows,
                failure_rows,
            )

        prediction = result["prediction"]

        if not_eligible_reason:
            status = "not_eligible"
        elif result["fallback_used"]:
            status = "fallback_naive"
        else:
            status = "forecast"

        rows.append({
            "crop": crop,
            "year": forecast_year,
            "model": model_name,
            "actual": actual,
            "prediction": prediction,
            "abs_error": (
                abs(actual - prediction)
                if np.isfinite(prediction) else np.nan
            ),
            "status": status,
            "failed": result["failed"],
            "fallback_used": result["fallback_used"],
            "failure_reason": result["failure_reason"],
            "not_eligible_reason": not_eligible_reason,
            "clipped_to_zero": result["clipped_to_zero"],
            "selected_order": result["selected_order"],
            "validation_mae": result["validation_mae"],
            "n_valid_candidates": result["n_valid_candidates"],
            "n_training_observations": len(history),
            "training_start_year": int(years[0]),
            "training_end_year": int(years[i - 1]),
        })

    return rows



# ============================================================
# 6. RUN ALL MODELS FOR ALL CROPS
# ============================================================

def shared_flag(predictions_df, models):
    """
    True for the rows whose crop-year has a forecast from EVERY model in
    `models`. These are the points on which the models are compared.
    """

    produced = predictions_df[
        predictions_df["model"].isin(models)
    ].dropna(subset=["prediction"])

    counts = produced.groupby(["crop", "year"]).size()

    keys = counts[counts == len(models)].index

    return pd.MultiIndex.from_frame(
        predictions_df[["crop", "year"]]
    ).isin(keys)


def run_all_models(crop_series):

    prediction_rows = []
    clipping_rows = []
    failure_rows = []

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

        print(
            f"Initial training observations: {MIN_TRAIN_YEARS}"
        )

        print(
            f"expanding-window test observations: "
            f"{len(series) - MIN_TRAIN_YEARS}"
        )

        for model_name in MODELS:

            rows = expanding_window_validation(
                crop,
                series,
                model_name,
                clipping_rows,
                failure_rows,
            )

            prediction_rows.extend(rows)

            valid = [r for r in rows if np.isfinite(r["prediction"])]

            print(f"\n--- {model_name} ---")
            print(
                "Predictions:",
                np.round([r["prediction"] for r in rows], 2)
            )
            print(
                "Actuals:",
                [r["actual"] for r in rows]
            )

            if valid:
                crop_mae = np.mean([r["abs_error"] for r in valid])
                print(f"MAE: {crop_mae:.2f}")

            if model_name == TUNED_NAME:
                orders = [r["selected_order"] for r in rows if r["selected_order"]]
                print("Selected orders:", orders if orders else "none")

            n_failed = sum(r["failed"] for r in rows)
            n_not_eligible = sum(r["status"] == "not_eligible" for r in rows)

            n_fallback = sum(r["fallback_used"] for r in rows)

            if n_fallback:
                print(f"Genuine failures handled with Naive fallback: {n_fallback}")

            if n_not_eligible:
                print(
                    f"NOT ELIGIBLE (too few known years, left empty): "
                    f"{n_not_eligible}"
                )

    predictions_df = pd.DataFrame(prediction_rows)

    if predictions_df.empty:
        return (
            predictions_df,
            pd.DataFrame(clipping_rows, columns=[
                "crop", "forecast_year", "validation_year", "model", "stage",
                "arima_order", "original_prediction", "corrected_prediction",
            ]),
            pd.DataFrame(failure_rows),
        )

    # Set 1: crop-years where the four existing models all have a forecast
    #        (this is the previous four-model comparison).
    predictions_df["in_four_model_set"] = shared_flag(
        predictions_df, BASE_MODELS
    )

    # Set 2: crop-years where ALL FIVE models have a forecast
    #        (the shared set used for the five-model comparison).
    predictions_df["in_shared_set"] = shared_flag(
        predictions_df, MODELS
    )

    return (
        predictions_df,
        pd.DataFrame(clipping_rows, columns=[
            "crop", "forecast_year", "validation_year", "model", "stage",
            "arima_order", "original_prediction", "corrected_prediction",
        ]),
        pd.DataFrame(failure_rows, columns=[
            "crop", "year", "model", "failure_reason", "fallback",
            "fallback_prediction",
        ]),
    )


# ============================================================
# 7. CREATE SUMMARY TABLES
# ============================================================

def summarize(predictions_df, models, flag_column):
    """
    Compare `models` on the rows where `flag_column` is True (the same
    crop-years for every model). Lowest MAE = best.

    The counts "Forecasts produced", "Failed forecasts", "Not eligible" and
    "Clipped to 0" cover ALL test points of the model, not only the shared set.
    """

    selected = predictions_df[predictions_df["model"].isin(models)]

    matched = selected[selected[flag_column]]

    if matched.empty:
        return pd.DataFrame(), pd.DataFrame()

    overall_rows = []
    crop_rows = []

    # Overall performance (pooled over all shared test points).
    for model_name in models:

        model_data = matched[matched["model"] == model_name]

        all_model_rows = predictions_df[
            predictions_df["model"] == model_name
        ]

        metrics = calculate_metrics(
            model_data["actual"],
            model_data["prediction"]
        )

        mean_crop_mae = (
            model_data.groupby("crop")["abs_error"].mean().mean()
        )

        overall_rows.append({
            "Model": model_name,
            "Observations": len(model_data),
            "Crops": model_data["crop"].nunique(),
            "MAE": metrics["MAE"],
            "Mean crop MAE": mean_crop_mae,
            "RMSE": metrics["RMSE"],
            "WAPE (%)": metrics["WAPE"],
            "Forecasts produced": int(all_model_rows["prediction"].notna().sum()),
            "Failed forecasts": int(all_model_rows["failed"].sum()),
            "Naive fallback forecasts": int(all_model_rows["fallback_used"].sum()),
            "Not eligible": int((all_model_rows["status"] == "not_eligible").sum()),
            "Clipped to 0": int(all_model_rows["clipped_to_zero"].sum()),
        })

    # Performance for each crop separately (shared points only).
    for crop in sorted(matched["crop"].unique()):

        crop_data = matched[matched["crop"] == crop]

        crop_block = []

        for model_name in models:

            model_data = crop_data[
                crop_data["model"] == model_name
            ]

            metrics = calculate_metrics(
                model_data["actual"],
                model_data["prediction"]
            )

            crop_block.append({
                "Crop": crop,
                "Model": model_name,
                "Observations": len(model_data),
                "MAE": metrics["MAE"],
                "RMSE": metrics["RMSE"],
                "WAPE (%)": metrics["WAPE"],
            })

        # These rows are descriptive model metrics only. The actual crop-level
        # selected model is determined separately against Naive using the
        # majority-of-comparable-test-years rule.
        crop_rows.extend(crop_block)

    overall_summary = pd.DataFrame(overall_rows)

    crop_summary = pd.DataFrame(crop_rows)

    overall_summary["MAE rank"] = (
        overall_summary["MAE"].rank(method="min").astype(int)
    )

    best_overall = overall_summary["MAE"].min()

    overall_summary["Lowest MAE"] = [
        "Yes" if abs(v - best_overall) < 1e-9 else ""
        for v in overall_summary["MAE"]
    ]

    overall_summary = overall_summary.sort_values(
        "MAE"
    ).reset_index(drop=True)

    return overall_summary, crop_summary


def create_crop_model_selection(predictions_df, clipping_df):
    """
    Select one model per crop using the professor's Naive-default rule.

    A candidate must beat Naive (lower absolute error) in a strict majority
    of the test years where BOTH models produced a forecast. The number of
    comparable test forecasts is reported for every candidate. If no
    alternative qualifies, Naive remains selected. Among qualifying
    alternatives, the one with the lowest MAE on its pairwise comparable
    years is selected.
    """

    rows = []
    selected_rows = []

    def clipping_counts(crop_name, model_name):
        if clipping_df.empty:
            return 0, 0

        test_count = int(
            (
                (clipping_df["crop"] == crop_name)
                & (clipping_df["model"] == model_name)
                & (clipping_df["stage"] == "test_forecast")
            ).sum()
        )

        tuning_count = 0

        if model_name == TUNED_NAME:
            # Count only validation clipping from the ARIMA order selected
            # for that crop and outer test year. Clipping events from other
            # candidate orders remain listed in the full clipping log.
            selected_orders = predictions_df[
                (predictions_df["crop"] == crop_name)
                & (predictions_df["model"] == TUNED_NAME)
                & (predictions_df["status"] == "forecast")
            ][["year", "selected_order"]].copy()

            tuning_events = clipping_df[
                (clipping_df["crop"] == crop_name)
                & (clipping_df["model"] == "Tuned ARIMA candidate")
                & (clipping_df["stage"] == "arima_tuning_validation")
            ].copy()

            if not selected_orders.empty and not tuning_events.empty:
                selected_orders["selected_order"] = (
                    selected_orders["selected_order"].astype(str)
                )
                tuning_events["arima_order"] = (
                    tuning_events["arima_order"].astype(str)
                )

                matched_events = tuning_events.merge(
                    selected_orders,
                    left_on=["forecast_year", "arima_order"],
                    right_on=["year", "selected_order"],
                    how="inner",
                )
                tuning_count = len(matched_events)

        return test_count, tuning_count

    for crop in sorted(predictions_df["crop"].unique()):
        crop_data = predictions_df[predictions_df["crop"] == crop]
        naive = crop_data[
            (crop_data["model"] == "Naive")
            & crop_data["prediction"].notna()
        ][["year", "actual", "prediction", "abs_error"]].rename(
            columns={"prediction": "naive_prediction", "abs_error": "naive_abs_error"}
        )

        if naive.empty:
            selected_rows.append({
                "Crop": crop, "Selected model": "No selection",
                "Selection reason": "Naive produced no valid test forecasts."
            })
            continue

        qualifying = []
        selected_basis_n = len(naive)
        selected_basis_wins = np.nan

        for candidate in [m for m in MODELS if m != "Naive"]:
            candidate_data = crop_data[
                (crop_data["model"] == candidate)
                & crop_data["prediction"].notna()
            ][["year", "actual", "prediction", "abs_error"]].rename(
                columns={"prediction": "candidate_prediction", "abs_error": "candidate_abs_error"}
            )

            paired = naive.merge(candidate_data, on=["year", "actual"], how="inner")
            n = len(paired)

            if n:
                wins = int((paired["candidate_abs_error"] < paired["naive_abs_error"]).sum())
                ties = int(np.isclose(
                    paired["candidate_abs_error"], paired["naive_abs_error"]
                ).sum())
                losses = n - wins - ties
                candidate_mae = float(paired["candidate_abs_error"].mean())
                naive_mae = float(paired["naive_abs_error"].mean())
                majority_required = n // 2 + 1
                qualifies = wins >= majority_required
            else:
                wins = ties = losses = 0
                candidate_mae = naive_mae = np.nan
                majority_required = 1
                qualifies = False

            candidate_clipped_test, candidate_clipped_tuning = clipping_counts(
                crop, candidate
            )
            naive_clipped_test, _ = clipping_counts(crop, "Naive")

            rows.append({
                "Crop": crop,
                "Candidate model": candidate,
                "Comparable test forecasts": n,
                "Candidate test forecasts clipped to 0": candidate_clipped_test,
                "Candidate tuning forecasts clipped to 0": candidate_clipped_tuning,
                "Naive test forecasts clipped to 0": naive_clipped_test,
                "Years candidate beat Naive": wins,
                "Ties": ties,
                "Years candidate lost to Naive": losses,
                "Majority required": majority_required,
                "Candidate MAE on comparable years": candidate_mae,
                "Naive MAE on comparable years": naive_mae,
                "Meets majority rule": "Yes" if qualifies else "No",
            })

            if qualifies:
                qualifying.append((candidate_mae, -wins, candidate, n, wins))

        if qualifying:
            qualifying.sort()
            chosen = qualifying[0][2]
            selected_basis_n = qualifying[0][3]
            selected_basis_wins = qualifying[0][4]
            reason = (
                "Selected because it beat Naive in a strict majority of its "
                "comparable test years; lowest MAE among qualifying alternatives."
            )
        else:
            chosen = "Naive"
            reason = (
                "Naive retained: no alternative beat it in a strict majority "
                "of comparable test years."
            )

        chosen_clipped_test, chosen_clipped_tuning = clipping_counts(crop, chosen)
        selected_rows.append({
            "Crop": crop,
            "Selected model": chosen,
            "Selection basis test forecasts": selected_basis_n,
            "Selected model years it beat Naive": selected_basis_wins,
            "Selected model test forecasts clipped to 0": chosen_clipped_test,
            "Selected model tuning forecasts clipped to 0": chosen_clipped_tuning,
            "Clipping review": (
                "Review clipping frequency; professor advises Naive if clipping is frequent."
                if chosen_clipped_test > 0 or chosen_clipped_tuning > 0
                else "No clipping recorded for selected model."
            ),
            "Selection reason": reason,
        })

    return pd.DataFrame(selected_rows), pd.DataFrame(rows)


def create_selected_model_rmse(predictions_df, selection_summary):
    """Calculate each crop's RMSE for its selected model.

    Only successful expanding-window test forecasts from the selected model
    are used. Rows marked fallback_naive are excluded because they are Naive
    fallback predictions, not forecasts produced by the selected model.
    """

    rows = []

    for _, selection in selection_summary.iterrows():
        crop = selection["Crop"]
        selected_model = selection["Selected model"]

        if selected_model == "No selection":
            rows.append({
                "Crop": crop,
                "Selected model": selected_model,
                "Test forecasts used": 0,
                "RMSE": np.nan,
            })
            continue

        selected_predictions = predictions_df[
            (predictions_df["crop"] == crop)
            & (predictions_df["model"] == selected_model)
            & (predictions_df["status"] == "forecast")
            & predictions_df["actual"].notna()
            & predictions_df["prediction"].notna()
        ]

        n_forecasts = len(selected_predictions)

        rmse = (
            float(np.sqrt(mean_squared_error(
                selected_predictions["actual"].astype(float),
                selected_predictions["prediction"].astype(float),
            )))
            if n_forecasts > 0
            else np.nan
        )

        rows.append({
            "Crop": crop,
            "Selected model": selected_model,
            "Test forecasts used": n_forecasts,
            "RMSE": rmse,
        })

    return pd.DataFrame(rows)


def create_sets_report(predictions_df):
    """
    How many test crop-years and crops each comparison uses.
    """

    one_model = predictions_df[predictions_df["model"] == BASE_MODELS[0]]

    tuned = predictions_df[predictions_df["model"] == TUNED_NAME]

    def row(name, data):
        return {
            "Set": name,
            "Test crop-years": len(data),
            "Crops": data["crop"].nunique(),
        }

    rows = [
        row("All expanding-window test crop-years", one_model),
        row(
            "Four existing models all have a forecast (previous comparison)",
            one_model[one_model["in_four_model_set"]],
        ),
        row(
            f"{TUNED_NAME} has a forecast",
            tuned[tuned["prediction"].notna()],
        ),
        row(
            f"{TUNED_NAME} not eligible (fewer than {TUNED_MIN_HISTORY} known years)",
            tuned[tuned["status"] == "not_eligible"],
        ),
        row(f"{TUNED_NAME} failed", tuned[tuned["status"] == "failed"]),
        row(
            "SHARED SET: all five models have a forecast",
            one_model[one_model["in_shared_set"]],
        ),
    ]

    return pd.DataFrame(rows)



# ============================================================
# 8. VISUALIZATION: FORECASTS VS ACTUAL
# ============================================================

def plot_forecasts_vs_actual(crop_series, predictions_df):

    for crop, series in crop_series.items():

        crop_predictions = predictions_df[
            predictions_df["crop"] == crop
        ]

        if crop_predictions.empty:
            continue

        fig, ax = plt.subplots(figsize=(12, 6))

        # Plot actual observations.
        ax.plot(
            series.index,
            series.values,
            label="Actual",
            marker="o",
            color="green",
            linewidth=2.5,
            markersize=7
        )

        # Plot each model's predictions.
        for model_name in MODELS:

            model_data = crop_predictions[
                (crop_predictions["model"] == model_name)
                & crop_predictions["prediction"].notna()
            ].sort_values("year")

            if model_data.empty:
                continue

            model_mae = model_data["abs_error"].mean()
            n_points = len(model_data)

            ax.plot(
                model_data["year"],
                model_data["prediction"],
                label=f"{model_name} (MAE={model_mae:.2f}, n={n_points})",
                linestyle="--",
                marker=MARKERS[model_name],
                color=COLORS[model_name],
                linewidth=1.8
            )

        forecast_start = series.index[MIN_TRAIN_YEARS]

        ax.axvline(
            x=forecast_start,
            color="black",
            linestyle=":",
            alpha=0.6,
            label="Forecast Start"
        )

        ax.set_title(
            f"expanding-window Forecast Comparison - {crop}",
            fontsize=14
        )

        ax.set_xlabel("Year")
        ax.set_ylabel("Number of Requests")

        ax.legend(loc="best")
        ax.grid(True, alpha=0.3)

        plt.tight_layout()

        safe_crop_name = re.sub(
            r'[\\/*?:"<>|]',
            "_",
            str(crop)
        )

        chart_path = (
            CHARTS_DIR /
            f"forecast_vs_actual_{safe_crop_name}.png"
        )

        plt.savefig(
            chart_path,
            dpi=150
        )

        if SHOW_PLOTS:
            plt.show()

        plt.close()

    print("\nForecast vs. actual charts saved.")


# ============================================================
# 9. VISUALIZATION: MAE BAR CHART
# ============================================================

def plot_mae_comparison(summary):
    """MAE of the five models on the shared set (same crop-years for all)."""

    if summary.empty:
        print("No results available for the MAE chart.")
        return

    fig, ax = plt.subplots(figsize=(10, 5))

    model_names = summary["Model"].tolist()
    maes = summary["MAE"].tolist()

    bars = ax.bar(
        model_names,
        maes,
        color=[COLORS[m] for m in model_names],
        edgecolor="black"
    )

    for bar, value in zip(bars, maes):

        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{value:.2f}",
            ha="center",
            va="bottom",
            fontsize=11,
            fontweight="bold"
        )

    ax.set_ylabel("MAE (number of requests)")

    ax.set_title(
        f"expanding-window MAE, Five Models, Shared Set of "
        f"{int(summary['Observations'].iloc[0])} Test Points "
        "(Lower is Better)",
        fontsize=14
    )

    ax.grid(True, axis="y", alpha=0.3)

    plt.tight_layout()

    chart_path = OUTPUT_DIR / "expanding-window_mae.png"

    plt.savefig(
        chart_path,
        dpi=150
    )

    if SHOW_PLOTS:
        plt.show()

    plt.close()

    print(f"MAE chart saved: {chart_path}")


# ============================================================
# 10. SAVE RESULTS
# ============================================================

def save_csv(df, name):

    df.to_csv(
        OUTPUT_DIR / name,
        index=False,
        encoding="utf-8-sig"
    )

    print(f"- {name}")


def save_results(
    predictions_df,
    five_overall,
    five_by_crop,
    four_all_overall,
    four_all_by_crop,
    four_shared_overall,
    four_shared_by_crop,
    sets_report,
    clipping_df,
    failure_df
):

    print("\nResults saved in:", OUTPUT_DIR)

    # Every forecast of every model, with all flags.
    save_csv(predictions_df, "predictions_by_crop.csv")

    # Main result: five models on the shared set.
    save_csv(five_overall, "model_comparison_results.csv")
    save_csv(five_by_crop, "model_comparison_by_crop.csv")

    # Previous four-model comparison (all crop-years of the four models).
    save_csv(four_all_overall, "model_comparison_four_models_all_points.csv")
    save_csv(four_all_by_crop, "model_comparison_four_models_all_points_by_crop.csv")

    # The four models on the SAME shared set as the five-model table.
    save_csv(four_shared_overall, "model_comparison_four_models_shared_set.csv")
    save_csv(four_shared_by_crop, "model_comparison_four_models_shared_set_by_crop.csv")

    # How many crop-years and crops each comparison uses.
    save_csv(sets_report, "comparison_sets_report.csv")

    # Tuned ARIMA: order chosen at every step.
    tuned = predictions_df[
        (predictions_df["model"] == TUNED_NAME)
        & (predictions_df["status"] != "not_eligible")
    ][[
        "crop", "year", "actual", "prediction", "abs_error",
        "selected_order", "validation_mae", "n_valid_candidates",
        "n_training_observations", "training_start_year",
        "training_end_year", "status", "failure_reason",
    ]]

    save_csv(tuned, "tuned_arima_selected_orders.csv")

    # Tuned ARIMA: crop-years without a forecast because of too little history.
    not_eligible = predictions_df[
        (predictions_df["model"] == TUNED_NAME)
        & (predictions_df["status"] == "not_eligible")
    ][[
        "crop", "year", "n_training_observations", "not_eligible_reason",
    ]]

    save_csv(not_eligible, "tuned_arima_not_eligible.csv")

    # Genuine model failures and their Naive fallback.
    save_csv(failure_df, "model_failures_and_naive_fallbacks.csv")

    # Every negative forecast clipped to zero, including ARIMA tuning folds.
    save_csv(clipping_df, "negative_forecasts_clipped_to_zero.csv")


# ============================================================
# 11. MAIN
# ============================================================

def print_table(title, table):

    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)
    print(table.round(2).to_string(index=False))


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    CHARTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("DATASET 2 - FIVE MODELS, EXPANDING-WINDOW expanding-window (MAE PRIMARY)")
    print("=" * 78)
    print(f"Input file: {DATA_PATH}")
    print(f"Output folder: {OUTPUT_DIR}")
    print(f"Initial training observations: {MIN_TRAIN_YEARS}")
    print(
        f"Tuned ARIMA: {len(ARIMA_ORDERS)} candidate orders, needs "
        f"{TUNED_MIN_HISTORY} known years"
    )
    print("=" * 78)

    # Load and validate data.
    crop_series = load_data()

    # Run expanding-window validation.
    predictions_df, clipping_df, failure_df = run_all_models(
        crop_series
    )

    if predictions_df.empty:
        print("\nNo predictions were generated.")
        return

    # How many crop-years each comparison uses.
    sets_report = create_sets_report(predictions_df)

    print_table("CROP-YEARS USED IN EACH COMPARISON", sets_report)

    # Three comparisons.
    five_overall, five_by_crop = summarize(
        predictions_df, MODELS, "in_shared_set"
    )

    four_all_overall, four_all_by_crop = summarize(
        predictions_df, BASE_MODELS, "in_four_model_set"
    )

    four_shared_overall, four_shared_by_crop = summarize(
        predictions_df, BASE_MODELS, "in_shared_set"
    )

    if five_overall.empty:
        print("\nNo crop-year has a forecast from all five models.")
        print("The five-model shared-set comparison cannot be calculated.")
        print("Saving forecasts, failures and clipping records for review.")
        save_csv(predictions_df, "predictions_by_crop.csv")
        save_csv(clipping_df, "negative_forecasts_clipped_to_zero.csv")
        save_csv(failure_df, "model_failures_and_naive_fallbacks.csv")
        selection_summary, selection_details = create_crop_model_selection(
            predictions_df, clipping_df
        )
        save_csv(selection_summary, "selected_model_by_crop.csv")
        save_csv(selection_details, "model_selection_vs_naive_by_crop.csv")

        selected_rmse = create_selected_model_rmse(
            predictions_df,
            selection_summary,
        )
        save_csv(selected_rmse, "selected_model_rmse_by_crop.csv")
        print_table("SELECTED-MODEL RMSE BY CROP", selected_rmse)
        return

    n_shared = int(five_overall["Observations"].iloc[0])
    n_shared_crops = int(five_overall["Crops"].iloc[0])

    print_table(
        f"A) FIVE MODELS on the shared set: {n_shared} test crop-years, "
        f"{n_shared_crops} crops  (sorted by MAE, lower is better)",
        five_overall
    )

    print_table(
        f"B) FOUR EXISTING MODELS on the same shared set "
        f"({n_shared} test crop-years, {n_shared_crops} crops)",
        four_shared_overall
    )

    print_table(
        "C) FOUR EXISTING MODELS on all their crop-years "
        "(the previous four-model comparison)",
        four_all_overall
    )

    print(
        "\nMAE = pooled over the test points of that table. Mean crop MAE = "
        "average of the per-crop MAEs.\nRMSE and WAPE are supplementary. "
        "'Forecasts produced', 'Failed forecasts', 'Not eligible' and "
        "'Clipped to 0'\ncount ALL test points of the model, not only the "
        "shared set."
    )

    print_table(
        "CROP-LEVEL MAE, FIVE MODELS (shared set)",
        five_by_crop
    )

    # Create visualizations.
    plot_forecasts_vs_actual(
        crop_series,
        predictions_df
    )

    plot_mae_comparison(
        five_overall
    )

    # Save CSV files.
    save_results(
        predictions_df,
        five_overall,
        five_by_crop,
        four_all_overall,
        four_all_by_crop,
        four_shared_overall,
        four_shared_by_crop,
        sets_report,
        clipping_df,
        failure_df,
    )

    # Crop-level selected model, applying Naive as the default.
    selection_summary, selection_details = create_crop_model_selection(
        predictions_df,
        clipping_df,
    )

    save_csv(selection_summary, "selected_model_by_crop.csv")
    save_csv(selection_details, "model_selection_vs_naive_by_crop.csv")

    selected_rmse = create_selected_model_rmse(
        predictions_df,
        selection_summary,
    )
    save_csv(selected_rmse, "selected_model_rmse_by_crop.csv")

    print_table("SELECTED MODEL FOR EACH CROP (NAIVE DEFAULT RULE)", selection_summary)
    print_table("SELECTED-MODEL RMSE BY CROP", selected_rmse)

    print("\n" + "=" * 78)
    print("FORECASTING EVALUATION COMPLETED")
    print(f"Output folder: {OUTPUT_DIR}")
    print("=" * 78)


if __name__ == "__main__":
    main()
