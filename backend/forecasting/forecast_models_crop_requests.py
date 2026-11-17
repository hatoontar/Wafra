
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
    mean_squared_error,
    mean_absolute_percentage_error
)


# ============================================================
# 1. SETTINGS
# ============================================================

HERE = Path(__file__).resolve().parent

DATA_PATH = HERE.parent / "data" / "crop_requests_cleaned.csv"

OUTPUT_DIR = HERE / "model_comparison_dataset2"
CHARTS_DIR = OUTPUT_DIR / "charts"

MIN_TRAIN_YEARS = 4
N_LAGS = 3

SHOW_PLOTS = True

MODELS = ["Naive", "ARIMA", "Holt", "XGBoost"]

COLORS = {
    "Naive": "gray",
    "ARIMA": "red",
    "Holt": "orange",
    "XGBoost": "purple"
}

MARKERS = {
    "Naive": "x",
    "ARIMA": "s",
    "Holt": "^",
    "XGBoost": "D"
}


# ============================================================
# 2. LOAD AND PREPARE DATA
# ============================================================

def load_data():

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")

    required_columns = ["year", "crop", "requests"]

    for column in required_columns:
        if column not in df.columns:
            raise ValueError(
                f"Missing required column: {column}"
            )

    df["crop"] = df["crop"].astype(str).str.strip()

    df["year"] = pd.to_numeric(
        df["year"], errors="coerce"
    )

    df["requests"] = pd.to_numeric(
        df["requests"], errors="coerce"
    )

    df = df.dropna(
        subset=["crop", "year", "requests"]
    )

    df["year"] = df["year"].astype(int)

    # Aggregate duplicate crop-year observations.
    df = (
        df.groupby(["crop", "year"], as_index=False)
        ["requests"]
        .sum()
    )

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

    return crop_series


# ============================================================
# 3. MODEL IMPLEMENTATIONS
# ============================================================

def naive_forecast(history, steps=1):
    """
    Naive: repeat the last observed value.
    """
    return np.repeat(history[-1], steps)


def arima_forecast(history, steps=1, order=(1, 1, 1)):
    """
    ARIMA(1,1,1).
    Fallback to Naive if the model fails.
    """

    try:
        model = ARIMA(history, order=order).fit()

        forecast = model.forecast(steps=steps)

        return np.asarray(forecast)

    except Exception:
        return naive_forecast(history, steps)


def holt_forecast(history, steps=1):
    """
    Holt's linear trend.
    Fallback to Naive if the model fails.
    """

    try:
        model = ExponentialSmoothing(
            history,
            trend="add",
            seasonal=None
        ).fit()

        forecast = model.forecast(steps=steps)

        return np.asarray(forecast)

    except Exception:
        return naive_forecast(history, steps)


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

    Fallback to Naive if there is insufficient history
    or if the model fails.
    """

    try:

        X, y, X_next = build_xgb_features(
            history,
            n_lags=n_lags
        )

        if X is None:
            return history[-1]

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

    except Exception:
        return history[-1]


# ============================================================
# 4. METRICS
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

    mape = (
        mean_absolute_percentage_error(
            actuals,
            predictions
        ) * 100
    )

    accuracy = 100 - mape

    return {
        "MAE": mae,
        "RMSE": rmse,
        "MAPE": mape,
        "Accuracy": accuracy
    }


# ============================================================
# 5. WALK-FORWARD VALIDATION FOR ONE CROP
# ============================================================

def walk_forward_validation(crop, series, model_name):
    """
    Expanding-window walk-forward validation.

    For each crop:
    1. Start with the first MIN_TRAIN_YEARS observations.
    2. Predict the next year.
    3. Append the actual observation to the history.
    4. Repeat until the end of the crop's available data.

    Each prediction is one-step-ahead.
    """

    history = list(series.iloc[:MIN_TRAIN_YEARS].values)

    test_years = series.index[MIN_TRAIN_YEARS:]

    predictions = []
    actuals = []
    years = []

    for year in test_years:

        actual = float(series.loc[year])

        # -------- MODEL DISPATCH --------

        if model_name == "Naive":

            yhat = naive_forecast(
                history,
                steps=1
            )[0]

        elif model_name == "ARIMA":

            yhat = arima_forecast(
                history,
                steps=1,
                order=(1, 1, 1)
            )[0]

        elif model_name == "Holt":

            yhat = holt_forecast(
                history,
                steps=1
            )[0]

        elif model_name == "XGBoost":

            yhat = xgb_forecast(
                history,
                n_lags=N_LAGS
            )

        else:
            raise ValueError(
                f"Unknown model: {model_name}"
            )

        # Crop requests cannot be negative.
        yhat = max(0, float(yhat))

        predictions.append(yhat)
        actuals.append(actual)
        years.append(int(year))

        # -------- WALK-FORWARD UPDATE --------
        # Append the actual value, not the prediction.

        history.append(actual)

    metrics = calculate_metrics(
        actuals,
        predictions
    )

    return {
        "crop": crop,
        "model": model_name,
        "years": years,
        "predictions": predictions,
        "actuals": actuals,
        **metrics
    }


# ============================================================
# 6. RUN ALL MODELS FOR ALL CROPS
# ============================================================

def run_all_models(crop_series):

    all_results = []
    prediction_rows = []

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
            f"Walk-forward test observations: "
            f"{len(series) - MIN_TRAIN_YEARS}"
        )

        for model_name in MODELS:

            result = walk_forward_validation(
                crop,
                series,
                model_name
            )

            all_results.append(result)

            print(f"\n--- {model_name} ---")
            print(
                "Predictions:",
                np.round(result["predictions"], 2)
            )
            print(
                "Actuals:",
                result["actuals"]
            )
            print(f"MAE:      {result['MAE']:.2f}")
            print(f"RMSE:     {result['RMSE']:.2f}")
            print(f"MAPE:     {result['MAPE']:.2f}%")
            print(f"Accuracy: {result['Accuracy']:.2f}%")

            for year, actual, prediction in zip(
                result["years"],
                result["actuals"],
                result["predictions"]
            ):

                prediction_rows.append({
                    "crop": crop,
                    "year": year,
                    "model": model_name,
                    "actual": actual,
                    "prediction": prediction
                })

    predictions_df = pd.DataFrame(prediction_rows)

    return all_results, predictions_df


# ============================================================
# 7. CREATE SUMMARY TABLES
# ============================================================

def create_summaries(predictions_df):

    overall_rows = []
    crop_rows = []

    # Overall performance across all crops.
    for model_name in MODELS:

        model_data = predictions_df[
            predictions_df["model"] == model_name
        ]

        if model_data.empty:
            continue

        metrics = calculate_metrics(
            model_data["actual"],
            model_data["prediction"]
        )

        overall_rows.append({
            "Model": model_name,
            "Observations": len(model_data),
            "MAE": metrics["MAE"],
            "RMSE": metrics["RMSE"],
            "MAPE (%)": metrics["MAPE"],
            "Accuracy (%)": metrics["Accuracy"]
        })

    # Performance for each crop separately.
    for crop in predictions_df["crop"].unique():

        crop_data = predictions_df[
            predictions_df["crop"] == crop
        ]

        for model_name in MODELS:

            model_data = crop_data[
                crop_data["model"] == model_name
            ]

            if model_data.empty:
                continue

            metrics = calculate_metrics(
                model_data["actual"],
                model_data["prediction"]
            )

            crop_rows.append({
                "Crop": crop,
                "Model": model_name,
                "Observations": len(model_data),
                "MAE": metrics["MAE"],
                "RMSE": metrics["RMSE"],
                "MAPE (%)": metrics["MAPE"],
                "Accuracy (%)": metrics["Accuracy"]
            })

    overall_summary = pd.DataFrame(overall_rows)

    crop_summary = pd.DataFrame(crop_rows)

    return overall_summary, crop_summary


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
                crop_predictions["model"] == model_name
            ].sort_values("year")

            if model_data.empty:
                continue

            model_mape = mean_absolute_percentage_error(
                model_data["actual"],
                model_data["prediction"]
            ) * 100

            ax.plot(
                model_data["year"],
                model_data["prediction"],
                label=f"{model_name} (MAPE={model_mape:.1f}%)",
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
            f"Walk-Forward Forecast Comparison - {crop}",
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
# 9. VISUALIZATION: MAPE BAR CHART
# ============================================================

def plot_mape_comparison(summary):

    if summary.empty:
        print("No results available for the MAPE chart.")
        return

    fig, ax = plt.subplots(figsize=(9, 5))

    model_names = summary["Model"].tolist()
    mapes = summary["MAPE (%)"].tolist()

    bars = ax.bar(
        model_names,
        mapes,
        color=[COLORS[m] for m in model_names],
        edgecolor="black"
    )

    # Reference lines from the professor's example.
    ax.axhline(
        y=20,
        color="green",
        linestyle="--",
        label="Good (20%)"
    )

    ax.axhline(
        y=30,
        color="orange",
        linestyle="--",
        label="Acceptable (30%)"
    )

    for bar, value in zip(bars, mapes):

        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{value:.1f}%",
            ha="center",
            va="bottom",
            fontsize=11,
            fontweight="bold"
        )

    ax.set_ylabel("MAPE (%)")

    ax.set_title(
        "Walk-Forward MAPE by Model (Lower is Better)",
        fontsize=14
    )

    ax.legend()
    ax.grid(True, axis="y", alpha=0.3)

    plt.tight_layout()

    chart_path = OUTPUT_DIR / "walk_forward_mape.png"

    plt.savefig(
        chart_path,
        dpi=150
    )

    if SHOW_PLOTS:
        plt.show()

    plt.close()

    print(f"MAPE chart saved: {chart_path}")


# ============================================================
# 10. SAVE RESULTS
# ============================================================

def save_results(
    predictions_df,
    overall_summary,
    crop_summary
):

    predictions_df.to_csv(
        OUTPUT_DIR / "predictions_by_crop.csv",
        index=False,
        encoding="utf-8-sig"
    )

    overall_summary.to_csv(
        OUTPUT_DIR / "model_comparison_results.csv",
        index=False,
        encoding="utf-8-sig"
    )

    crop_summary.to_csv(
        OUTPUT_DIR / "model_comparison_by_crop.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\nResults saved:")
    print("- predictions_by_crop.csv")
    print("- model_comparison_results.csv")
    print("- model_comparison_by_crop.csv")


# ============================================================
# 11. MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    CHARTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Load data.
    crop_series = load_data()

    # Run walk-forward validation.
    all_results, predictions_df = run_all_models(
        crop_series
    )

    if predictions_df.empty:
        print("\nNo predictions were generated.")
        return

    # Create summary tables.
    overall_summary, crop_summary = create_summaries(
        predictions_df
    )

    # Display overall summary.
    print("\n" + "=" * 70)
    print("WALK-FORWARD VALIDATION SUMMARY")
    print("=" * 70)

    print(
        overall_summary.round(2).to_string(index=False)
    )

    print("=" * 70)

    # Display crop-level results.
    print("\nCROP-LEVEL MODEL COMPARISON")

    print(
        crop_summary.round(2).to_string(index=False)
    )

    # Create visualizations.
    plot_forecasts_vs_actual(
        crop_series,
        predictions_df
    )

    plot_mape_comparison(
        overall_summary
    )

    # Save CSV files.
    save_results(
        predictions_df,
        overall_summary,
        crop_summary
    )

    print("\n" + "=" * 70)
    print("FORECASTING EVALUATION COMPLETED")
    print(f"Output folder: {OUTPUT_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()
