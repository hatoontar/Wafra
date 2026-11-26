"""
Final Annual Forecasting Code for Dataset 2 (Crop Requests)
========================================================

Purpose
-------
This script generates one final annual forecast for each crop in
crop_requests_grouped.csv.

It uses:
    1. selected_model_by_crop.csv
       The model selected for each crop by forecast_models_crop_requests.py.
    2. selected_model_rmse_by_crop.csv
       The selected model's crop-specific expanding-window RMSE.

The selected model is fitted again using ALL available observations through
the latest historical year. This is the final model fit for the next year; it is not a repeat
of the expanding-window evaluation.

Input files (created by the evaluation script):
    backend/forecasting/model_comparison_dataset2_grouped/selected_model_by_crop.csv
    backend/forecasting/application_evaluation_dataset2/selected_model_rmse_by_crop.csv

Input dataset:
    backend/data/crop_requests_grouped.csv
    columns: crop, year, requests

Output:
    backend/forecasting/future_crop_requests_{year}/
        future_crop_requests_{year}.csv
        future_crop_requests_clipping_log.csv

Professor's crop-forecast requirements implemented:
    - Forecast year: one year after the latest historical year.
    - Crop-specific RMSE from the selected model's expanding-window test errors.
    - Prediction interval: forecast +/- 1.28 * crop-specific RMSE.
    - Lower bound clipped at zero.
    - ConfidenceLevel = 0.80.
    - PredictionHorizon = 365.
    - Values are requests, NOT tons or kilograms.
    - Tuned ARIMA's final order is selected using historical validation only,
      then refitted using all observations through the latest historical year.
    - Negative forecasts are clipped to zero and logged.

This script does not connect to or modify the database. It does not create
database ForecastIDs or modify the input dataset.
"""

import warnings
warnings.filterwarnings("ignore")

from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing


# ============================================================
# 1. SETTINGS
# ============================================================

HERE = Path(__file__).resolve().parent

DATA_PATH = HERE.parent / "data" / "crop_requests_grouped.csv"

# These are the results produced by forecast_models_crop_requests.py.
EVALUATION_DIR = HERE / "model_comparison_dataset2_grouped"

SELECTED_MODEL_PATH = EVALUATION_DIR / "selected_model_by_crop.csv"
SELECTED_RMSE_PATH = HERE / "application_evaluation_dataset2" / "selected_model_rmse_by_crop.csv"

# Final forecasts are saved separately from evaluation results.
OUTPUT_DIR = None
CHARTS_DIR = None

FORECAST_YEAR = None
LAST_HISTORICAL_YEAR = None

MIN_TRAIN_YEARS = 4
N_LAGS = 3

CONFIDENCE_LEVEL = 0.80
INTERVAL_MULTIPLIER = 1.28
PREDICTION_HORIZON = 365

TUNED_NAME = "Tuned ARIMA"

ARIMA_ORDERS = [
    (p, d, q)
    for p in range(2)
    for d in range(2)
    for q in range(2)
]

TUNED_VALIDATION_STEPS = 2
TUNED_MIN_HISTORY = 6


# ============================================================
# 2. LOAD AND VALIDATE INPUTS
# ============================================================

def load_crop_data(input_file=DATA_PATH):
    input_file = Path(input_file)
    """Load the grouped crop dataset and validate its historical years."""

    if not input_file.exists():
        raise FileNotFoundError(
            f"Dataset not found: {input_file}"
        )

    df = pd.read_csv(input_file, encoding="utf-8-sig")

    required_columns = ["crop", "year", "requests"]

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
            f"{len(invalid)} row(s) contain missing or invalid values:\n"
            + invalid.head(10).to_string(index=False)
        )

    if not np.all(df["year"] == np.floor(df["year"])):
        raise ValueError("The year column contains non-integer values.")

    if (df["requests"] < 0).any():
        raise ValueError("Request counts cannot be negative.")

    df["crop"] = df["crop"].astype(str)
    df["year"] = df["year"].astype(int)
    df["requests"] = df["requests"].astype(float)

    duplicated = df[df.duplicated(["crop", "year"], keep=False)]

    if not duplicated.empty:
        raise ValueError(
            "Duplicate crop-year records found:\n"
            + duplicated.sort_values(["crop", "year"]).to_string(index=False)
        )

    if df.empty:
        raise ValueError("The historical dataset is empty.")

    latest_year = int(df["year"].max())
    crop_series = {}

    for crop in sorted(df["crop"].unique()):
        crop_data = df[df["crop"] == crop].sort_values("year")

        years = crop_data["year"].tolist()
        expected_years = list(range(years[0], years[-1] + 1))

        if years != expected_years:
            raise ValueError(
                f"Non-consecutive years for crop {crop!r}: {years}"
            )

        if years[-1] != latest_year:
            raise ValueError(
                f"{crop!r} has data through {years[-1]}, not "
                f"{latest_year}. A {latest_year + 1} forecast must be one year "
                f"ahead; check the missing {latest_year} record before forecasting."
            )

        if len(crop_data) < MIN_TRAIN_YEARS:
            raise ValueError(
                f"{crop!r} has only {len(crop_data)} observations; "
                f"at least {MIN_TRAIN_YEARS} are required."
            )

        series = crop_data.set_index("year")["requests"].astype(float)
        crop_series[crop] = series

    return crop_series


def load_model_selection(crop_names, selection_file=SELECTED_MODEL_PATH):
    selection_file = Path(selection_file)
    """Load the selected model for each crop."""

    if not selection_file.exists():
        raise FileNotFoundError(
            f"Selected-model file not found: {selection_file}\n"
            "Run forecast_models_crop_requests.py first."
        )

    selection = pd.read_csv(
        selection_file,
        encoding="utf-8-sig"
    )

    required_columns = ["Crop", "Selected model"]

    for column in required_columns:
        if column not in selection.columns:
            raise ValueError(
                f"{selection_file.name} is missing column {column!r}."
            )

    if selection["Crop"].duplicated().any():
        duplicates = selection.loc[
            selection["Crop"].duplicated(keep=False), "Crop"
        ].tolist()
        raise ValueError(
            f"Duplicate crop names in selected-model file: {duplicates}"
        )

    selected = dict(
        zip(selection["Crop"].astype(str), selection["Selected model"].astype(str))
    )

    missing = sorted(set(crop_names) - set(selected))
    extra = sorted(set(selected) - set(crop_names))

    if missing or extra:
        raise ValueError(
            "Crop names in the evaluation results do not match the dataset.\n"
            f"Missing from selected-model file: {missing}\n"
            f"Extra in selected-model file: {extra}"
        )

    allowed_models = {"Naive", "ARIMA", "Holt", "XGBoost", TUNED_NAME}

    invalid_models = {
        crop: model
        for crop, model in selected.items()
        if model not in allowed_models
    }

    if invalid_models:
        raise ValueError(
            f"Unknown or unselected models in selection file: {invalid_models}"
        )

    return selected


def load_selected_rmse(crop_names, selected_models, rmse_file=SELECTED_RMSE_PATH):
    rmse_file = Path(rmse_file)
    """Load the selected model's crop-specific expanding-window RMSE."""

    if not rmse_file.exists():
        raise FileNotFoundError(
            f"Selected-model RMSE file not found: {rmse_file}\n"
            "Run forecast_models_crop_requests.py first."
        )

    rmse_df = pd.read_csv(
        rmse_file,
        encoding="utf-8-sig"
    )

    required_columns = [
        "Crop",
        "Selected model",
        "Test forecasts used",
        "RMSE",
    ]

    for column in required_columns:
        if column not in rmse_df.columns:
            raise ValueError(
                f"{rmse_file.name} is missing column {column!r}."
            )

    if rmse_df["Crop"].duplicated().any():
        duplicates = rmse_df.loc[
            rmse_df["Crop"].duplicated(keep=False), "Crop"
        ].tolist()
        raise ValueError(
            f"Duplicate crop names in RMSE file: {duplicates}"
        )

    rmse_df["Crop"] = rmse_df["Crop"].astype(str)
    rmse_df["Selected model"] = rmse_df["Selected model"].astype(str)
    rmse_df["Test forecasts used"] = pd.to_numeric(
        rmse_df["Test forecasts used"], errors="coerce"
    )
    rmse_df["RMSE"] = pd.to_numeric(rmse_df["RMSE"], errors="coerce")

    rmse_map = {}

    for _, row in rmse_df.iterrows():
        crop = row["Crop"]
        rmse_map[crop] = {
            "model": row["Selected model"],
            "test_forecasts_used": row["Test forecasts used"],
            "rmse": row["RMSE"],
        }

    missing = sorted(set(crop_names) - set(rmse_map))
    extra = sorted(set(rmse_map) - set(crop_names))

    if missing or extra:
        raise ValueError(
            "Crop names in the RMSE results do not match the dataset.\n"
            f"Missing from RMSE file: {missing}\n"
            f"Extra in RMSE file: {extra}"
        )

    for crop in crop_names:
        info = rmse_map[crop]

        if info["model"] != selected_models[crop]:
            raise ValueError(
                f"Selected model mismatch for {crop!r}: "
                f"selection file says {selected_models[crop]!r}, "
                f"RMSE file says {info['model']!r}."
            )

        if pd.isna(info["rmse"]) or not np.isfinite(info["rmse"]):
            raise ValueError(f"Missing or invalid selected-model RMSE for {crop!r}.")

        if info["rmse"] < 0:
            raise ValueError(f"Negative RMSE found for {crop!r}.")

        if pd.isna(info["test_forecasts_used"]) or info["test_forecasts_used"] < 1:
            raise ValueError(
                f"No valid expanding-window test forecasts were used "
                f"to calculate RMSE for {crop!r}."
            )

    return rmse_map


# ============================================================
# 3. MODEL IMPLEMENTATIONS
#    Same model definitions and settings as the evaluation script.
# ============================================================

def naive_forecast(history):
    """Repeat the last observed value."""
    return float(history[-1])


def arima_forecast(history, order=(1, 1, 1)):
    """ARIMA forecast one year ahead."""
    model = ARIMA(
        np.asarray(history, dtype=float),
        order=order
    ).fit()

    forecast = model.forecast(steps=1)
    return float(np.asarray(forecast)[0])


def holt_forecast(history):
    """Holt's additive linear trend forecast one year ahead."""
    model = ExponentialSmoothing(
        np.asarray(history, dtype=float),
        trend="add",
        seasonal=None
    ).fit()

    forecast = model.forecast(1)
    return float(np.asarray(forecast)[0])


def build_xgb_features(history, n_lags=3):
    """Build the same three annual lag features used in evaluation."""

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
    """XGBoost one-year-ahead forecast with the evaluation settings."""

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
# 4. TUNED ARIMA FINAL ORDER SELECTION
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
    """Clip a finite negative forecast to zero and record the event."""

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
        return 0.0

    return prediction


def tune_final_arima_order(history, crop, clipping_rows):
    """
    Select Tuned ARIMA's final order using the last two historical years
    as chronological one-step-ahead validation observations.

    The future forecast year is not used during order selection.
    Each candidate is fitted on the earlier history, predicts the next
    historical year, then incorporates that year's actual value before
    predicting the final historical validation year.
    """

    history = np.asarray(history, dtype=float)

    if len(history) < TUNED_MIN_HISTORY:
        raise ValueError(
            f"Tuned ARIMA needs at least {TUNED_MIN_HISTORY} known years; "
            f"history has {len(history)}."
        )

    years = np.arange(
        LAST_HISTORICAL_YEAR - len(history) + 1,
        LAST_HISTORICAL_YEAR + 1,
        dtype=int
    )

    fit_part = history[:-TUNED_VALIDATION_STEPS]
    validation_actuals = history[-TUNED_VALIDATION_STEPS:]
    validation_years = years[-TUNED_VALIDATION_STEPS:]

    scores = []

    for order in ARIMA_ORDERS:
        try:
            fold_history = fit_part.copy()
            fold_errors = []

            for actual, validation_year in zip(
                validation_actuals, validation_years
            ):
                raw_prediction = arima_forecast(
                    fold_history,
                    order=order
                )

                prediction = record_clipped_forecast(
                    raw_prediction,
                    clipping_rows,
                    crop=crop,
                    forecast_year=FORECAST_YEAR,
                    validation_year=validation_year,
                    model_name="Tuned ARIMA candidate",
                    stage="final_order_validation",
                    arima_order=order,
                )

                fold_errors.append(abs(float(actual) - prediction))

                # Add the actual historical value before the next fold.
                fold_history = np.append(
                    fold_history,
                    float(actual)
                )

            scores.append((
                float(np.mean(fold_errors)),
                sum(order),
                order
            ))

        except Exception:
            continue

    if not scores:
        raise ValueError(
            "No Tuned ARIMA candidate completed both final validation forecasts."
        )

    # Same tie-breaking rule as the evaluation script.
    scores.sort(key=lambda row: (row[0], row[1], row[2]))

    best_mae, _, best_order = scores[0]

    return best_order, best_mae, len(scores)


# ============================================================
# 5. GENERATE ONE FINAL FORECAST PER CROP
# ============================================================

def generate_crop_forecast(
    crop,
    series,
    selected_model,
    rmse_info,
    clipping_rows
):
    """Fit the selected model on all history and forecast the next year."""

    history = series.to_numpy(dtype=float)
    history_years = series.index.to_numpy(dtype=int)

    if int(history_years[-1]) != LAST_HISTORICAL_YEAR:
        raise ValueError(
            f"{crop!r} does not have a {LAST_HISTORICAL_YEAR} observation. "
            f"A one-year-ahead {FORECAST_YEAR} forecast cannot be generated."
        )

    selected_order = ""
    tuning_validation_mae = np.nan
    valid_tuning_candidates = np.nan
    forecast_model = selected_model
    status = "forecast"
    failure_reason = ""

    try:
        if selected_model == "Naive":
            raw_prediction = naive_forecast(history)

        elif selected_model == "ARIMA":
            raw_prediction = arima_forecast(
                history,
                order=(1, 1, 1)
            )

        elif selected_model == "Holt":
            raw_prediction = holt_forecast(history)

        elif selected_model == "XGBoost":
            raw_prediction = xgb_forecast(
                history,
                n_lags=N_LAGS
            )

        elif selected_model == TUNED_NAME:
            order, tuning_validation_mae, valid_tuning_candidates = (
                tune_final_arima_order(
                    history,
                    crop,
                    clipping_rows
                )
            )

            selected_order = str(order)

            # Refit the chosen order using ALL observations through the latest historical year.
            raw_prediction = arima_forecast(
                history,
                order=order
            )

        else:
            raise ValueError(f"Unsupported selected model: {selected_model}")

        prediction = record_clipped_forecast(
            raw_prediction,
            clipping_rows,
            crop=crop,
            forecast_year=FORECAST_YEAR,
            model_name=selected_model,
            stage=f"final_{FORECAST_YEAR}_forecast",
            arima_order=selected_order,
        )

    except Exception as error:
        # Match the evaluation script's genuine-failure Naive fallback rule.
        failure_reason = str(error)
        forecast_model = "Naive (fallback)"
        status = "fallback_naive"
        prediction = naive_forecast(history)

        # Naive is the last observed value, so it cannot be negative
        # because the input dataset has already been validated.

    crop_rmse = float(rmse_info["rmse"])

    lower_bound = max(
        0.0,
        prediction - INTERVAL_MULTIPLIER * crop_rmse
    )

    upper_bound = prediction + INTERVAL_MULTIPLIER * crop_rmse

    return {
        "Crop": crop,
        "ForecastYear": FORECAST_YEAR,
        "SelectedModel": selected_model,
        "ForecastModelUsed": forecast_model,
        "Status": status,
        "PredictedRequests": prediction,
        "LowerBoundRequests": lower_bound,
        "UpperBoundRequests": upper_bound,
        "RMSE": crop_rmse,
        "TestForecastsUsedForRMSE": int(rmse_info["test_forecasts_used"]),
        "ConfidenceLevel": CONFIDENCE_LEVEL,
        "PredictionHorizon": PREDICTION_HORIZON,
        "TrainingStartYear": int(history_years[0]),
        "TrainingEndYear": int(history_years[-1]),
        "TunedARIMAOrder": selected_order,
        "TunedARIMAValidationMAE": tuning_validation_mae,
        "TunedARIMAValidCandidates": valid_tuning_candidates,
        "FailureReason": failure_reason,
    }


# ============================================================
# 6. CHARTS
# ============================================================

def create_forecast_charts(crop_series, forecasts_df):
    """Save one UI-style bar chart comparing annual forecasts for all crops."""

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    # Sort crops from highest to lowest predicted demand.
    chart_data = forecasts_df.sort_values(
        "PredictedRequests",
        ascending=False
    ).reset_index(drop=True)

    crops = chart_data["Crop"].astype(str).tolist()
    predictions = chart_data["PredictedRequests"].astype(float).to_numpy()
    lower_bounds = chart_data["LowerBoundRequests"].astype(float).to_numpy()
    upper_bounds = chart_data["UpperBoundRequests"].astype(float).to_numpy()

    # Match the green, red, and orange bar colors used in the app screenshots.
    ui_colors = [
        "#4CAF50",
        "#B3261E",
        "#D97927",
        "#397F46",
    ]
    bar_colors = [ui_colors[i % len(ui_colors)] for i in range(len(crops))]

    fig, ax = plt.subplots(figsize=(16, 5.5))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    positions = np.arange(len(crops))

    ax.bar(
        positions,
        predictions,
        color=bar_colors,
        width=0.62,
        zorder=3
    )

    # Show each crop's 80% prediction interval on its forecast bar.
    ax.errorbar(
        positions,
        predictions,
        yerr=[
            predictions - lower_bounds,
            upper_bounds - predictions
        ],
        fmt="none",
        ecolor="#344054",
        elinewidth=1.2,
        capsize=3,
        capthick=1.2,
        zorder=4
    )

    ax.set_title(
        f"{FORECAST_YEAR} Forecasted Crop Requests",
        fontsize=15,
        fontweight="bold",
        color="#182230",
        pad=18
    )
    ax.set_xlabel("Crop", fontsize=10, labelpad=12, color="#344054")
    ax.set_ylabel("Predicted number of requests", fontsize=10, color="#344054")
    ax.set_xticks(positions)
    ax.set_xticklabels(crops, fontsize=8)
    ax.set_ylim(bottom=0)
    ax.grid(
        axis="y",
        color="#E5E7EB",
        linestyle="--",
        linewidth=0.8,
        zorder=0
    )
    ax.set_axisbelow(True)

    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)

    ax.tick_params(axis="both", length=0, colors="#667085", pad=8)
    plt.tight_layout()

    chart_path = CHARTS_DIR / "future_forecast_all_crops.png"
    fig.savefig(chart_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


# ============================================================
# 7. MAIN
# ============================================================

def main(input_file=DATA_PATH, selection_file=SELECTED_MODEL_PATH,
         rmse_file=SELECTED_RMSE_PATH, output_dir=None):
    global LAST_HISTORICAL_YEAR, FORECAST_YEAR, OUTPUT_DIR, CHARTS_DIR

    crop_series = load_crop_data(input_file)
    LAST_HISTORICAL_YEAR = max(int(series.index[-1]) for series in crop_series.values())
    FORECAST_YEAR = LAST_HISTORICAL_YEAR + 1
    OUTPUT_DIR = Path(output_dir) if output_dir is not None else HERE / f"future_crop_requests_{FORECAST_YEAR}"
    CHARTS_DIR = OUTPUT_DIR / "charts"

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 78)
    print(f"DATASET 2 - FINAL {FORECAST_YEAR} CROP REQUEST FORECASTS")
    print("=" * 78)
    print(f"Input dataset: {input_file}")
    print(f"Evaluation RMSE: {rmse_file}")
    print(f"Output folder: {OUTPUT_DIR}")
    print(f"Forecast year: {FORECAST_YEAR}")
    print(f"Confidence level: {CONFIDENCE_LEVEL:.0%}")
    print(f"Prediction interval multiplier: {INTERVAL_MULTIPLIER}")
    print(f"Prediction horizon: {PREDICTION_HORIZON} days")
    print("=" * 78)

    crop_names = list(crop_series.keys())

    selected_models = load_model_selection(crop_names, selection_file)
    selected_rmse = load_selected_rmse(
        crop_names,
        selected_models, rmse_file
    )

    forecast_rows = []
    clipping_rows = []

    for crop, series in crop_series.items():

        selected_model = selected_models[crop]
        rmse_info = selected_rmse[crop]

        print(f"\nForecasting {crop}...")
        print(f"Selected model: {selected_model}")
        print(f"Selected-model RMSE: {rmse_info['rmse']:.4f}")

        result = generate_crop_forecast(
            crop,
            series,
            selected_model,
            rmse_info,
            clipping_rows
        )

        forecast_rows.append(result)

        print(
            f"{FORECAST_YEAR} predicted requests: "
            f"{result['PredictedRequests']:.2f}"
        )
        print(
            f"80% interval: "
            f"[{result['LowerBoundRequests']:.2f}, "
            f"{result['UpperBoundRequests']:.2f}]"
        )

        if result["Status"] == "fallback_naive":
            print(
                "WARNING: selected model failed; Naive fallback was used. "
                f"Reason: {result['FailureReason']}"
            )

    forecasts_df = pd.DataFrame(forecast_rows)
    clipping_df = pd.DataFrame(
        clipping_rows,
        columns=[
            "crop",
            "forecast_year",
            "validation_year",
            "model",
            "stage",
            "arima_order",
            "original_prediction",
            "corrected_prediction",
        ]
    )

    forecasts_path = OUTPUT_DIR / f"future_crop_requests_{FORECAST_YEAR}.csv"
    clipping_path = OUTPUT_DIR / "future_crop_requests_clipping_log.csv"

    forecasts_df.to_csv(
        forecasts_path,
        index=False,
        encoding="utf-8-sig"
    )

    clipping_df.to_csv(
        clipping_path,
        index=False,
        encoding="utf-8-sig"
    )

    create_forecast_charts(crop_series, forecasts_df)

    print("\n" + "=" * 78)
    print(f"FINAL {FORECAST_YEAR} FORECASTS")
    print("=" * 78)

    display_columns = [
        "Crop",
        "SelectedModel",
        "PredictedRequests",
        "LowerBoundRequests",
        "UpperBoundRequests",
        "RMSE",
        "Status",
    ]

    print(
        forecasts_df[display_columns]
        .round(2)
        .to_string(index=False)
    )

    print("\nFiles saved:")
    print(f"- {forecasts_path}")
    print(f"- {clipping_path}")
    print(f"- Forecast bar chart (all crops): {CHARTS_DIR / 'future_forecast_all_crops.png'}")
    print(f"\nFINAL {FORECAST_YEAR} CROP FORECASTING COMPLETED")
    print("=" * 78)


    return forecasts_df


if __name__ == "__main__":
    main()
