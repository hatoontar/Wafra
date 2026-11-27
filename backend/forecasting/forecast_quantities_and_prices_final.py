"""
Dataset 3 Forecasting
Professor-aligned expanding-window comparison:
1. Naive
2. ARIMA(1,1,1) / ARIMAX when is_rutab varies
3. Holt Linear Trend
4. XGBoost
5. Additional ARIMA comparison: the 8 (p,d,q) orders with p, d, q <= 1

Initial training: nearest 80% of available monthly observations.
Testing: remaining months; application horizon remains three months.

Evaluation strategies (kept separate in every saved result):
- expanding_window : FINAL evaluation for all four categories. One-step-ahead
  forecasts; the actual value of each test month is added before the next one.
  These are repeated 1-month-ahead forecasts, NOT 1-, 2- and 3-month-ahead.
- rolling_origin_expanding : official multi-horizon evaluation. Refit at each
  origin and retain test-period forecasts up to three months ahead.
- fixed_window   : supplementary fixed-origin evaluation only.

Experimental model rankings are descriptive, not independent validation.
Approved model choices remain fixed unless manually reviewed. Horizon counts
are reported in n_observations.

Non-negativity rule (all models, all stages):
  a finite negative prediction is set to 0 and recorded; it is NOT treated as a
  model failure and is NOT replaced by Naive. Naive fallback is kept only for
  genuine failures (fitting errors or non-finite predictions).

ARIMA order selection uses internal expanding-window validation on the
history available at each forecast step. Test-month actuals are never used
to select the order. Validation predictions are clipped at zero before MAPE.
"""

from pathlib import Path
import itertools
import warnings
import re
import unicodedata

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor

if __package__:
    from .category_catalog import CATEGORY_CATALOG
else:
    from category_catalog import CATEGORY_CATALOG

warnings.filterwarnings("ignore")


# --------------------------------------------------
# 1. PATHS AND SETTINGS
# --------------------------------------------------
HERE = Path(__file__).resolve().parent
DATA_PATH = HERE.parent / "data" / "quantities_and_prices_cleaned_for_forecasting.csv"
OUTPUT_DIR = HERE / "results_dataset3"
SHOW_PLOTS = False  # Set True to display charts after saving them.

YEAR_COL = "year"
MONTH_COL = "month"
PRODUCT_COL = "category"
TARGET_COL = "quantity"
RUTAB_COL = "is_rutab"

TRAIN_RATIO = 0.8
MAX_HORIZON = 3
START_DATE = TRAIN_END_DATE = None
TEST_DATES = pd.DatetimeIndex([])
INITIAL_TRAIN_SIZE = 0
APPROVED_MODELS = {"Feed": "Holt", "Fruits": "XGBoost",
                   "Dates": "ARIMA(1,1,1)", "Vegetables": "Tuned ARIMA"}
ACTIVE_MODELS = {}
INITIAL_VALIDATION_SIZE = 8
LAGS = [1, 2, 3]

# Evaluation strategy labels used in every saved result.
EXPANDING = "expanding_window"
FIXED = "fixed_window"

# Models that existed before the improvement round (used for the "Before" bars).
BEFORE_MODELS = ["Naive", "ARIMA(1,1,1)", "Holt"]

# Ties in accuracy are resolved in favour of the simpler model (this order).
MODEL_PRIORITY = ["Naive", "ARIMA(1,1,1)", "Holt", "XGBoost", "Tuned ARIMA"]
ACCURACY_TIE_TOLERANCE = 1e-6  # percentage points

# Dataset name written in the chart subtitles.
CHART_DATASET_LABEL = "Processed forecasting dataset"

# Experimental rankings are descriptive; approved models stay fixed.
SELECTION_BASIS_NOTE = "Experimental rankings use the observed test period; not independent validation."


# Professor's simplification: p, d, q <= 1 gives these 8 candidate orders:
# (0,0,0) (0,0,1) (0,1,0) (0,1,1) (1,0,0) (1,0,1) (1,1,0) (1,1,1)
ARIMA_ORDERS = list(itertools.product(range(2), repeat=3))


# --------------------------------------------------
# 2. LOAD AND VALIDATE DATA
# --------------------------------------------------
def load_data():
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Could not find cleaned Dataset 3 file: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")

    required_columns = [
        YEAR_COL, MONTH_COL, PRODUCT_COL, TARGET_COL, RUTAB_COL
    ]
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df = df[required_columns].copy()

    for col in [YEAR_COL, MONTH_COL, TARGET_COL, RUTAB_COL]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    if df[[YEAR_COL, MONTH_COL, TARGET_COL, RUTAB_COL]].isna().any().any():
        raise ValueError("Missing or invalid numeric values found.")

    if not np.isfinite(df[[YEAR_COL, MONTH_COL, TARGET_COL, RUTAB_COL]].to_numpy()).all():
        raise ValueError("Non-finite numeric values found.")
    if (df[TARGET_COL] < 0).any():
        raise ValueError("Negative quantities found.")
    for col in [YEAR_COL, MONTH_COL, RUTAB_COL]:
        if (df[col] % 1 != 0).any():
            raise ValueError(f"Non-integer values in {col}.")
    df[YEAR_COL] = df[YEAR_COL].astype(int)
    df[MONTH_COL] = df[MONTH_COL].astype(int)
    df[RUTAB_COL] = df[RUTAB_COL].astype(int)

    if not df[MONTH_COL].between(1, 12).all():
        raise ValueError("Invalid month values found.")

    if not df[RUTAB_COL].isin([0, 1]).all():
        raise ValueError("is_rutab must contain only 0 or 1.")

    if df[PRODUCT_COL].isna().any():
        raise ValueError("Missing category values found.")

    df["date"] = pd.to_datetime(
        dict(year=df[YEAR_COL], month=df[MONTH_COL], day=1)
    )

    if df.empty:
        raise ValueError("Empty cleaned dataset.")
    if df.duplicated(["date", PRODUCT_COL, RUTAB_COL]).any():
        raise ValueError("Duplicate cleaned category-month-Rutab rows.")
    # National monthly aggregation. This also combines regular dates and
    # Rutab into one dates target. is_rutab=1 if Rutab was recorded that month.
    df = (
        df.groupby(["date", PRODUCT_COL], as_index=False)
        .agg(
            actual=(TARGET_COL, "sum"),
            is_rutab=(RUTAB_COL, "max"),
        )
    )

    df["is_imputed"] = False
    if AUDIT_PATH is not None:
        audit = pd.read_csv(AUDIT_PATH, encoding="utf-8-sig")
        filled = audit.loc[audit["action"].eq("forward_fill"), ["date", "category"]].copy()
        filled["date"] = pd.to_datetime(filled["date"])
        keys = pd.MultiIndex.from_frame(filled)
        df["is_imputed"] = pd.MultiIndex.from_frame(df[["date", PRODUCT_COL]]).isin(keys)
    return df


# --------------------------------------------------
# 3. PREPARE ONE MONTHLY SERIES PER CATEGORY
# --------------------------------------------------
def prepare_product_series(df, product_name):
    product_df = df[df[PRODUCT_COL] == product_name].copy()
    product_df = product_df.sort_values("date")

    expected_dates = pd.date_range(START_DATE, TEST_DATES[-1], freq="MS")
    product_df = product_df.set_index("date").reindex(expected_dates)
    product_df.index.name = "date"

    if product_df["actual"].isna().any():
        missing_dates = product_df.index[
            product_df["actual"].isna()
        ].strftime("%Y-%m").tolist()
        raise ValueError(
            f"{product_name}: missing monthly observations: {missing_dates}"
        )

    product_df["is_rutab"] = product_df["is_rutab"].astype(int)
    product_df["actual"] = product_df["actual"].astype(float)

    if len(product_df) != INITIAL_TRAIN_SIZE + len(TEST_DATES):
        raise ValueError(
            f"{product_name}: unexpected number of monthly observations, "
            f"found {len(product_df)}."
        )

    return product_df[["actual", "is_rutab", "is_imputed"]]


# --------------------------------------------------
# 4. METRICS
# --------------------------------------------------
def calculate_metrics(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    mae = mean_absolute_error(actual, predicted)
    rmse = np.sqrt(mean_squared_error(actual, predicted))

    # MAPE is undefined for zero actual values, so exclude those observations.
    nonzero_mask = actual != 0
    if nonzero_mask.any():
        mape = (
            np.abs(
                (actual[nonzero_mask] - predicted[nonzero_mask])
                / actual[nonzero_mask]
            ).mean() * 100
        )
    else:
        mape = np.nan

    accuracy = 100 - mape if np.isfinite(mape) else np.nan

    return {"MAE": mae, "RMSE": rmse, "MAPE": mape, "Accuracy": accuracy}


def calculate_mape(actual, predicted):
    """MAPE used for ARIMA order selection; zero actuals are excluded."""
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    nonzero_mask = actual != 0

    if not nonzero_mask.any():
        return np.nan

    return float(
        np.mean(
            np.abs(
                (actual[nonzero_mask] - predicted[nonzero_mask])
                / actual[nonzero_mask]
            )
        ) * 100
    )


# --------------------------------------------------
# 5. NON-NEGATIVITY, FORECAST VALIDATION AND FALLBACK
# --------------------------------------------------
CLIPPING_COLUMNS = [
    "evaluation_strategy", "stage", "category", "model", "forecast_date",
    "arima_order", "validation_date",
    "original_prediction", "corrected_prediction",
]


def naive_forecast(history):
    """Professor's Naive method: repeat the last observed value."""
    return float(history["actual"].iloc[-1])


def apply_non_negativity(value, clipping_rows=None, **context):
    """
    Professor's rule: a finite negative prediction becomes 0 (not Naive).
    The change is recorded in clipping_rows. A non-finite prediction is a
    genuine model failure, so it raises and the existing fallback logic runs.
    """
    value = float(value)

    if not np.isfinite(value):
        raise ValueError(f"Invalid forecast value: {value}")

    if value < 0:
        if clipping_rows is not None:
            clipping_rows.append({
                **context,
                "original_prediction": value,
                "corrected_prediction": 0.0,
            })
        return 0.0

    return value


def validate_forecast(value, history, clipping_rows=None, **context):
    """
    Reject non-finite forecasts (genuine failures -> Naive fallback).
    Clip finite negative forecasts to zero and record them.
    """
    return apply_non_negativity(value, clipping_rows, **context)


def clip_forecast_path(raw_values, history, clipping_rows, category, model,
                       strategy, dates=None, stage_suffix="test"):
    """Apply the non-negativity rule to a multi-step forecast path."""
    dates = TEST_DATES if dates is None else dates
    corrected = []
    for date, value in zip(dates, raw_values):
        corrected.append(validate_forecast(
            value, history, clipping_rows,
            evaluation_strategy=strategy,
            stage=f"{strategy}_{stage_suffix}",
            category=category, model=model,
            forecast_date=date,
        ))
    return corrected


def forecast_with_fallback(model_name, forecast_function, history,
                           failure_rows, category, forecast_date,
                           clipping_rows=None, strategy=EXPANDING):
    """
    Run a model; if it fails (fitting error or non-finite value), use Naive.
    A finite negative value is clipped to zero and recorded; it is not a failure.
    """
    try:
        prediction = validate_forecast(
            forecast_function(), history, clipping_rows,
            evaluation_strategy=strategy, stage=f"{strategy}_test",
            category=category, model=model_name, forecast_date=forecast_date,
        )
        return prediction, False
    except Exception as exc:
        fallback = naive_forecast(history)
        failure_rows.append({
            "category": category,
            "forecast_date": forecast_date,
            "model": model_name,
            "error": str(exc),
            "fallback": "Naive",
        })
        return fallback, True


# --------------------------------------------------
# 6. ARIMA / ARIMAX
# --------------------------------------------------
def should_use_rutab_exog(history):
    """Include is_rutab only if both 0 and 1 occur in the available history."""
    return history["is_rutab"].nunique() > 1


def fit_arima_and_forecast(history, order, future_is_rutab, future_date):
    """
    Fit ARIMA. Include is_rutab as exogenous input only when it varies
    in the training history and a prior-year flag is available. Otherwise use plain ARIMA.
    """
    values = history["actual"].astype(float)

    if future_is_rutab is not None and should_use_rutab_exog(history):
        exog_train = history[["is_rutab"]].astype(float)
        exog_future = pd.DataFrame(
            {"is_rutab": [int(future_is_rutab)]},
            index=pd.DatetimeIndex([future_date], name="date")
        )
        fitted = ARIMA(values, order=order, exog=exog_train).fit()
        forecast = fitted.forecast(steps=1, exog=exog_future)
    else:
        fitted = ARIMA(values, order=order).fit()
        forecast = fitted.forecast(steps=1)

    return float(np.asarray(forecast)[0])


def interpret_arima_order(order, rutab_exog_used):
    """
    Plain-language meaning of a selected order for statsmodels ARIMA.
    statsmodels default trend: no constant when d > 0, constant when d = 0.

    ARIMA(0,1,0) without drift (and without a regressor) is a random walk, so
    its forecast is the last observed value = Naive. With the is_rutab
    regressor it is NOT identical to Naive.
    ARIMA(0,0,0) with the default constant forecasts the historical mean.
    """
    order = tuple(int(v) for v in order)

    if order == (0, 1, 0):
        if rutab_exog_used:
            return (
                "ARIMA(0,1,0) WITH the is_rutab regressor (ARIMAX): random walk "
                "plus a Rutab effect. Not necessarily equivalent to Naive."
            )
        return (
            "ARIMA(0,1,0) WITHOUT the is_rutab regressor: random walk without "
            "drift, equivalent to Naive (forecast = last observed value)."
        )

    if order == (0, 0, 0):
        return (
            "Mean/constant-type model (default constant, no differencing): "
            "NOT Naive."
        )

    return "Standard ARIMA order."


# --------------------------------------------------
# 7. SELECT ARIMA ORDER USING INTERNAL VALIDATION MAPE
# --------------------------------------------------
def tune_arima_order(history, category, forecast_date, clipping_rows=None,
                     strategy=EXPANDING):
    """
    Compare the 8 orders (p, d, q <= 1) using expanding-window validation.
    Only history available before forecast_date is used.
    Historical validation uses the prior-year flag when available; otherwise
    plain ARIMA is used. Negative validation predictions are clipped to zero
    before MAPE.
    Ties are resolved in favor of the simpler order (lower p+d+q).
    """
    if len(history) <= INITIAL_VALIDATION_SIZE:
        raise ValueError("Not enough observations for internal ARIMA validation.")

    order_scores = []

    for order in ARIMA_ORDERS:
        validation_actuals = []
        validation_predictions = []
        failed_reason = None

        for validation_index in range(
            INITIAL_VALIDATION_SIZE, len(history)
        ):
            inner_train = history.iloc[:validation_index]
            actual = float(history["actual"].iloc[validation_index])
            validation_date = history.index[validation_index]
            prior_date = validation_date - pd.DateOffset(years=1)
            future_flag = (int(inner_train.loc[prior_date, "is_rutab"])
                           if prior_date in inner_train.index else None)

            try:
                prediction = fit_arima_and_forecast(
                    inner_train, order, future_flag, history.index[validation_index]
                )
                prediction = validate_forecast(
                    prediction, inner_train, clipping_rows,
                    evaluation_strategy=strategy,
                    stage=f"{strategy}_arima_validation",
                    category=category, model="Tuned ARIMA candidate",
                    forecast_date=forecast_date,
                    arima_order=str(order),
                    validation_date=history.index[validation_index],
                )
                validation_actuals.append(actual)
                validation_predictions.append(prediction)
            except Exception as exc:
                failed_reason = str(exc)
                break

        if failed_reason is None and validation_predictions:
            validation_mape = calculate_mape(
                validation_actuals, validation_predictions
            )
            if np.isfinite(validation_mape):
                order_scores.append({
                    "category": category,
                    "forecast_date": forecast_date,
                    "order": str(order),
                    "p": order[0],
                    "d": order[1],
                    "q": order[2],
                    "complexity": sum(order),
                    "validation_MAPE": validation_mape,
                    "validation_folds": len(validation_predictions),
                    "status": "success",
                    "error": "",
                })
            else:
                order_scores.append({
                    "category": category,
                    "forecast_date": forecast_date,
                    "order": str(order),
                    "p": order[0],
                    "d": order[1],
                    "q": order[2],
                    "complexity": sum(order),
                    "validation_MAPE": np.nan,
                    "validation_folds": len(validation_predictions),
                    "status": "failed",
                    "error": "MAPE could not be calculated.",
                })
        else:
            order_scores.append({
                "category": category,
                "forecast_date": forecast_date,
                "order": str(order),
                "p": order[0],
                "d": order[1],
                "q": order[2],
                "complexity": sum(order),
                "validation_MAPE": np.nan,
                "validation_folds": len(validation_predictions),
                "status": "failed",
                "error": failed_reason or "No validation predictions.",
            })

    successful_orders = [
        row for row in order_scores
        if row["status"] == "success"
    ]

    if not successful_orders:
        return None, order_scores

    # Lowest MAPE wins; ties go to the simpler order.
    successful_orders.sort(
        key=lambda row: (row["validation_MAPE"], row["complexity"])
    )
    best_order = tuple(
        int(value) for value in successful_orders[0]["order"].strip("()").split(",")
    )

    return best_order, order_scores


# --------------------------------------------------
# 8. HOLT AND XGBOOST
# --------------------------------------------------
def holt_forecast(history):
    model = ExponentialSmoothing(
        history["actual"].astype(float),
        trend="add",
        seasonal=None
    ).fit()
    return float(np.asarray(model.forecast(1))[0])


def create_xgboost_training_data(history):
    rows = []
    targets = []

    values = history["actual"].to_numpy(dtype=float)
    dates = history.index
    rutab_flags = history["is_rutab"].to_numpy(dtype=int)

    for i in range(max(LAGS), len(history)):
        features = [values[i - lag] for lag in LAGS]
        features.extend([
            dates[i].month,
            dates[i].quarter,
            rutab_flags[i],
        ])
        rows.append(features)
        targets.append(values[i])

    return np.asarray(rows), np.asarray(targets)


def xgboost_forecast(history, future_date, future_is_rutab):
    X_train, y_train = create_xgboost_training_data(history)

    if len(X_train) == 0:
        raise ValueError("Not enough history for XGBoost lag features.")

    values = history["actual"].to_numpy(dtype=float)
    future_features = [values[-lag] for lag in LAGS]
    future_features.extend([
        future_date.month,
        future_date.quarter,
        int(future_is_rutab),
    ])

    model = XGBRegressor(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.1,
        objective="reg:squarederror",
        random_state=42,
        verbosity=0,
    )
    model.fit(X_train, y_train)
    return float(model.predict(np.asarray([future_features]))[0])


# --------------------------------------------------
# 9. EXPANDING-WINDOW FORECASTING (FINAL EVALUATION)
# --------------------------------------------------
def forecast_product(monthly, product_name):
    history = monthly.loc[:TRAIN_END_DATE].copy()
    test = monthly.loc[TEST_DATES].copy()

    if len(history) != INITIAL_TRAIN_SIZE or len(test) != len(TEST_DATES):
        raise ValueError(
            f"{product_name}: unexpected training/test length."
        )

    model_names = [
        "Naive", "ARIMA(1,1,1)", "Holt", "XGBoost", "Tuned ARIMA"
    ]
    predictions = {name: [] for name in model_names}
    fallback_flags = {name: [] for name in model_names}
    selected_orders = []
    validation_score_rows = []
    failure_rows = []
    clipping_rows = []

    for test_date in TEST_DATES:
        # Use only the prior-year flag available at the forecast origin.
        future_flag = prior_year_flags(history, [test_date])[0]

        # Naive
        predictions["Naive"].append(validate_forecast(
            naive_forecast(history), history, clipping_rows,
            evaluation_strategy=EXPANDING, stage=f"{EXPANDING}_test",
            category=product_name, model="Naive", forecast_date=test_date,
        ))
        fallback_flags["Naive"].append(False)

        # Fixed ARIMA(1,1,1): negative -> 0; Naive fallback only on genuine failure.
        pred, used_fallback = forecast_with_fallback(
            "ARIMA(1,1,1)",
            lambda: fit_arima_and_forecast(
                history, (1, 1, 1), future_flag, test_date
            ),
            history, failure_rows, product_name, test_date,
            clipping_rows, EXPANDING
        )
        predictions["ARIMA(1,1,1)"].append(pred)
        fallback_flags["ARIMA(1,1,1)"].append(used_fallback)

        # Holt: negative -> 0; Naive fallback only on genuine failure.
        pred, used_fallback = forecast_with_fallback(
            "Holt",
            lambda: holt_forecast(history),
            history, failure_rows, product_name, test_date,
            clipping_rows, EXPANDING
        )
        predictions["Holt"].append(pred)
        fallback_flags["Holt"].append(used_fallback)

        # XGBoost: a finite negative prediction is clipped to zero (not a
        # failure); a genuine failure (fit error or non-finite value) -> Naive.
        try:
            xgb_prediction = xgboost_forecast(
                history, test_date, future_flag
            )
            xgb_prediction = validate_forecast(
                xgb_prediction, history, clipping_rows,
                evaluation_strategy=EXPANDING, stage=f"{EXPANDING}_test",
                category=product_name, model="XGBoost", forecast_date=test_date,
            )
            predictions["XGBoost"].append(xgb_prediction)
            fallback_flags["XGBoost"].append(False)
        except Exception as exc:
            predictions["XGBoost"].append(naive_forecast(history))
            fallback_flags["XGBoost"].append(True)
            failure_rows.append({
                "category": product_name,
                "forecast_date": test_date,
                "model": "XGBoost",
                "error": str(exc),
                "fallback": "Naive",
            })

        # Additional tuned ARIMA comparison.
        best_order = None
        scores = []
        exog_used = should_use_rutab_exog(history)
        try:
            best_order, scores = tune_arima_order(
                history, product_name, test_date, clipping_rows, EXPANDING
            )
            validation_score_rows.extend(scores)
            if best_order is None:
                raise RuntimeError("All 8 ARIMA orders failed internal validation.")
            tuned_prediction = fit_arima_and_forecast(
                history, best_order, future_flag, test_date
            )
            tuned_prediction = validate_forecast(
                tuned_prediction, history, clipping_rows,
                evaluation_strategy=EXPANDING, stage=f"{EXPANDING}_test",
                category=product_name, model="Tuned ARIMA",
                forecast_date=test_date, arima_order=str(best_order),
            )
            tuned_fallback = False
            selected_orders.append({
                "evaluation_strategy": EXPANDING,
                "category": product_name,
                "forecast_date": test_date,
                "selected_order": str(best_order),
                "fallback_used": False,
                "interpretation": interpret_arima_order(best_order, exog_used),
            })
        except Exception as exc:
            # Keep the professor-aligned Naive fallback for model failure.
            tuned_prediction = naive_forecast(history)
            tuned_fallback = True
            selected_orders.append({
                "evaluation_strategy": EXPANDING,
                "category": product_name,
                "forecast_date": test_date,
                "selected_order": (
                    f"{best_order} - final fit failed; Naive fallback"
                    if best_order is not None
                    else "No valid order; Naive fallback"
                ),
                "fallback_used": True,
                "interpretation": "Genuine model failure: Naive fallback used.",
            })
            failure_rows.append({
                "category": product_name,
                "forecast_date": test_date,
                "model": "Tuned ARIMA",
                "error": str(exc),
                "fallback": "Naive",
            })

        predictions["Tuned ARIMA"].append(tuned_prediction)
        fallback_flags["Tuned ARIMA"].append(tuned_fallback)

        # After all forecasts for this month, append its actual observation
        # and observed Rutab indicator before forecasting the next month.
        history = pd.concat([history, monthly.loc[[test_date]]])

    actual_values = test["actual"].to_numpy(dtype=float)
    prediction_rows = []
    metric_rows = []

    for model_name, model_predictions in predictions.items():
        predicted_values = np.asarray(model_predictions, dtype=float)

        model_fallbacks = fallback_flags[model_name]
        for date, actual, predicted, fallback_used in zip(
            TEST_DATES, actual_values, predicted_values, model_fallbacks
        ):
            prediction_rows.append({
                "evaluation_strategy": EXPANDING,
                "category": product_name,
                "date": date,
                "model": model_name,
                "actual": actual,
                "predicted": predicted,
                "naive_fallback_used": bool(fallback_used),
                "is_imputed": bool(test.loc[date, "is_imputed"]),
            })

        # All model predictions should cover all three test months.
        if len(predicted_values) == len(TEST_DATES) and np.isfinite(predicted_values).all():
            metrics = calculate_metrics(actual_values, predicted_values)
            metric_rows.append({
                "evaluation_strategy": EXPANDING,
                "category": product_name,
                "model": model_name,
                **metrics,
                "successful_test_months": len(TEST_DATES),
                "naive_fallback_months": int(sum(model_fallbacks)),
                "comparison_eligible": True,
            })
        else:
            metric_rows.append({
                "evaluation_strategy": EXPANDING,
                "category": product_name,
                "model": model_name,
                "MAE": np.nan,
                "RMSE": np.nan,
                "MAPE": np.nan,
                "Accuracy": np.nan,
                "successful_test_months": int(np.isfinite(predicted_values).sum()),
                "naive_fallback_months": int(sum(model_fallbacks)),
                "comparison_eligible": False,
            })

    return (
        prediction_rows,
        metric_rows,
        selected_orders,
        validation_score_rows,
        failure_rows,
        clipping_rows,
    )



# --------------------------------------------------
# 10. FIXED-ORIGIN TRAINING / TEST (SUPPLEMENTARY)
# --------------------------------------------------
def forecast_product_fixed_window(monthly, product_name):
    """
    Fixed-origin evaluation:
    - Fit using the initial training period.
    - Forecast all test months without adding test actuals to training.
    - Multi-step models use their own forecast path, not test actuals.
    - Finite negative predictions are set to zero and recorded.
    """
    history = monthly.loc[:TRAIN_END_DATE].copy()
    test = monthly.loc[TEST_DATES].copy()

    if len(history) != INITIAL_TRAIN_SIZE or len(test) != len(TEST_DATES):
        raise ValueError(
            f"{product_name}: unexpected training/test length."
        )

    actual_values = test["actual"].to_numpy(dtype=float)
    # Supplementary simulated-future evaluation: use the same calendar month
    # from one year earlier, rather than carrying forward the last flag.
    future_flags = prior_year_flags(monthly, TEST_DATES)

    model_names = [
        "Naive", "ARIMA(1,1,1)", "Holt", "XGBoost", "Tuned ARIMA"
    ]
    predictions = {}
    fallback_flags = {}
    failure_rows = []
    selected_orders = []
    validation_score_rows = []
    clipping_rows = []

    # Naive: repeat the last observed training value at every horizon.
    predictions["Naive"] = clip_forecast_path(
        [naive_forecast(history)] * len(TEST_DATES), history, clipping_rows,
        product_name, "Naive", FIXED
    )
    fallback_flags["Naive"] = [False] * len(TEST_DATES)

    # Fixed ARIMA(1,1,1): one fit, multi-step forecast from the fixed origin.
    try:
        values = history["actual"].astype(float)
        if should_use_rutab_exog(history):
            exog_train = history[["is_rutab"]].astype(float)
            exog_future = pd.DataFrame(
                {"is_rutab": future_flags},
                index=TEST_DATES
            )
            fitted = ARIMA(
                values, order=(1, 1, 1), exog=exog_train
            ).fit()
            raw = np.asarray(
                fitted.forecast(steps=len(TEST_DATES), exog=exog_future), dtype=float
            )
        else:
            fitted = ARIMA(values, order=(1, 1, 1)).fit()
            raw = np.asarray(fitted.forecast(steps=len(TEST_DATES)), dtype=float)

        if len(raw) != len(TEST_DATES) or not np.isfinite(raw).all():
            raise ValueError(f"Invalid fixed ARIMA forecasts: {raw}")
        predictions["ARIMA(1,1,1)"] = clip_forecast_path(
            raw, history, clipping_rows, product_name, "ARIMA(1,1,1)", FIXED
        )
        fallback_flags["ARIMA(1,1,1)"] = [False] * len(TEST_DATES)
    except Exception as exc:
        predictions["ARIMA(1,1,1)"] = [naive_forecast(history)] * len(TEST_DATES)
        fallback_flags["ARIMA(1,1,1)"] = [True] * len(TEST_DATES)
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "ARIMA(1,1,1)", "error": str(exc),
            "fallback": "Naive for all test horizons",
        })

    # Holt: fit once to the fixed-origin history and forecast all test steps.
    try:
        fitted_holt = ExponentialSmoothing(
            history["actual"].astype(float),
            trend="add", seasonal=None
        ).fit()
        raw = np.asarray(fitted_holt.forecast(len(TEST_DATES)), dtype=float)
        if len(raw) != len(TEST_DATES) or not np.isfinite(raw).all():
            raise ValueError(f"Invalid fixed Holt forecasts: {raw}")
        predictions["Holt"] = clip_forecast_path(
            raw, history, clipping_rows, product_name, "Holt", FIXED
        )
        fallback_flags["Holt"] = [False] * len(TEST_DATES)
    except Exception as exc:
        predictions["Holt"] = [naive_forecast(history)] * len(TEST_DATES)
        fallback_flags["Holt"] = [True] * len(TEST_DATES)
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "Holt", "error": str(exc),
            "fallback": "Naive for all test horizons",
        })

    # XGBoost: train once; recursively feed its own predictions into lag features.
    # A negative prediction is clipped to zero and the CLIPPED value is used as
    # the next lag, so the recursive path stays non-negative.
    xgb_predictions = []
    xgb_fallbacks = []
    try:
        X_train, y_train = create_xgboost_training_data(history)
        if len(X_train) == 0:
            raise ValueError("Not enough history for XGBoost lag features.")
        xgb_model = XGBRegressor(
            n_estimators=100, max_depth=3, learning_rate=0.1,
            objective="reg:squarederror", random_state=42, verbosity=0
        )
        xgb_model.fit(X_train, y_train)
        recursive_values = history["actual"].to_numpy(dtype=float).tolist()

        for future_date, future_flag in zip(TEST_DATES, future_flags):
            features = [recursive_values[-lag] for lag in LAGS]
            features.extend([
                future_date.month, future_date.quarter, future_flag
            ])
            prediction = float(
                xgb_model.predict(np.asarray([features]))[0]
            )
            prediction = validate_forecast(
                prediction, history, clipping_rows,
                evaluation_strategy=FIXED, stage=f"{FIXED}_test",
                category=product_name, model="XGBoost",
                forecast_date=future_date,
            )
            xgb_predictions.append(prediction)
            xgb_fallbacks.append(False)
            recursive_values.append(prediction)

        predictions["XGBoost"] = xgb_predictions
        fallback_flags["XGBoost"] = xgb_fallbacks
    except Exception as exc:
        # Genuine failure (fit error or non-finite value): Naive for all test
        # horizons, like the other fixed-window models.
        predictions["XGBoost"] = [naive_forecast(history)] * len(TEST_DATES)
        fallback_flags["XGBoost"] = [True] * len(TEST_DATES)
        # Drop clipping records of the discarded XGBoost path.
        clipping_rows[:] = [
            row for row in clipping_rows
            if not (row["model"] == "XGBoost" and row["stage"] == f"{FIXED}_test")
        ]
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "XGBoost", "error": str(exc),
            "fallback": "Naive for all test horizons",
        })

    # Tuned ARIMA: select once using only the initial training months, then forecast all test steps.
    best_order = None
    exog_used = should_use_rutab_exog(history)
    try:
        best_order, scores = tune_arima_order(
            history, product_name, TEST_DATES[0], clipping_rows, FIXED
        )
        validation_score_rows.extend(scores)
        if best_order is None:
            raise RuntimeError(
                "All 8 ARIMA orders failed internal validation."
            )

        values = history["actual"].astype(float)
        if exog_used:
            exog_train = history[["is_rutab"]].astype(float)
            exog_future = pd.DataFrame(
                {"is_rutab": future_flags}, index=TEST_DATES
            )
            tuned_fit = ARIMA(
                values, order=best_order, exog=exog_train
            ).fit()
            raw = np.asarray(
                tuned_fit.forecast(steps=len(TEST_DATES), exog=exog_future), dtype=float
            )
        else:
            tuned_fit = ARIMA(values, order=best_order).fit()
            raw = np.asarray(tuned_fit.forecast(steps=len(TEST_DATES)), dtype=float)

        if len(raw) != len(TEST_DATES) or not np.isfinite(raw).all():
            raise ValueError(f"Invalid fixed Tuned ARIMA forecasts: {raw}")

        predictions["Tuned ARIMA"] = clip_forecast_path(
            raw, history, clipping_rows, product_name, "Tuned ARIMA", FIXED
        )
        fallback_flags["Tuned ARIMA"] = [False] * len(TEST_DATES)
        for forecast_date in TEST_DATES:
            selected_orders.append({
                "evaluation_strategy": FIXED,
                "category": product_name,
                "forecast_date": forecast_date,
                "selected_order": str(best_order),
                "fallback_used": False,
                "interpretation": interpret_arima_order(best_order, exog_used),
            })
    except Exception as exc:
        predictions["Tuned ARIMA"] = [naive_forecast(history)] * len(TEST_DATES)
        fallback_flags["Tuned ARIMA"] = [True] * len(TEST_DATES)
        for forecast_date in TEST_DATES:
            selected_orders.append({
                "evaluation_strategy": FIXED,
                "category": product_name,
                "forecast_date": forecast_date,
                "selected_order": (
                    f"{best_order} - fixed-origin fit failed; Naive fallback"
                    if best_order is not None
                    else "No valid order; Naive fallback"
                ),
                "fallback_used": True,
                "interpretation": "Genuine model failure: Naive fallback used.",
            })
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "Tuned ARIMA", "error": str(exc),
            "fallback": "Naive for all test horizons",
        })

    prediction_rows = []
    metric_rows = []
    for model_name in model_names:
        predicted_values = np.asarray(predictions[model_name], dtype=float)
        flags = fallback_flags[model_name]
        for date, actual, predicted, fallback_used in zip(
            TEST_DATES, actual_values, predicted_values, flags
        ):
            prediction_rows.append({
                "evaluation_strategy": FIXED,
                "category": product_name,
                "date": date,
                "model": model_name,
                "actual": actual,
                "predicted": predicted,
                "naive_fallback_used": bool(fallback_used),
                "is_imputed": bool(test.loc[date, "is_imputed"]),
            })

        if len(predicted_values) == len(TEST_DATES) and np.isfinite(predicted_values).all():
            metrics = calculate_metrics(actual_values, predicted_values)
            metric_rows.append({
                "evaluation_strategy": FIXED,
                "category": product_name,
                "model": model_name,
                **metrics,
                "successful_test_months": len(TEST_DATES),
                "naive_fallback_months": int(sum(flags)),
                "comparison_eligible": True,
            })
        else:
            metric_rows.append({
                "evaluation_strategy": FIXED,
                "category": product_name,
                "model": model_name,
                "MAE": np.nan, "RMSE": np.nan, "MAPE": np.nan,
                "Accuracy": np.nan,
                "successful_test_months": int(np.isfinite(predicted_values).sum()),
                "naive_fallback_months": int(sum(flags)),
                "comparison_eligible": False,
            })

    return (
        prediction_rows, metric_rows, selected_orders,
        validation_score_rows, failure_rows, clipping_rows
    )


def create_window_strategy_comparison(expanding_metrics, fixed_metrics):
    """Compare MAPE for matching dataset/category/model rows."""
    expanding = expanding_metrics.copy()
    fixed = fixed_metrics.copy()
    if expanding.empty or fixed.empty:
        return pd.DataFrame()

    expanding = expanding[
        ["category", "model", "MAPE", "comparison_eligible"]
    ].rename(columns={
        "MAPE": "expanding_window_MAPE",
        "comparison_eligible": "expanding_comparison_eligible",
    })
    fixed = fixed[
        ["category", "model", "MAPE", "comparison_eligible"]
    ].rename(columns={
        "MAPE": "fixed_window_MAPE",
        "comparison_eligible": "fixed_comparison_eligible",
    })
    comparison = expanding.merge(fixed, on=["category", "model"], how="outer")
    comparison["better_strategy"] = np.where(
        comparison["expanding_window_MAPE"].isna()
        | comparison["fixed_window_MAPE"].isna(),
        "Not comparable",
        np.where(
            comparison["expanding_window_MAPE"] < comparison["fixed_window_MAPE"],
            "Expanding-window",
            np.where(
                comparison["fixed_window_MAPE"] < comparison["expanding_window_MAPE"],
                "Fixed-origin",
                "Tie",
            ),
        ),
    )
    comparison["fixed_minus_expanding_MAPE"] = (
        comparison["fixed_window_MAPE"]
        - comparison["expanding_window_MAPE"]
    )
    return comparison


# --------------------------------------------------
# 9A. ROLLING-ORIGIN EXPANDING-WINDOW EVALUATION
# --------------------------------------------------
def forecast_multi_step_for_rolling(model_name, history, future_dates, future_flags,
                                    category, clipping_rows):
    """Refit at an origin and forecast the requested 1-3 months without adding actuals."""
    h = len(future_dates)
    values = history["actual"].astype(float)
    flags = np.asarray(future_flags, dtype=float)

    if model_name == "Naive":
        raw = np.repeat(float(values.iloc[-1]), h)
    elif model_name == "Holt":
        fit = ExponentialSmoothing(values, trend="add", seasonal=None).fit()
        raw = np.asarray(fit.forecast(h), dtype=float)
    elif model_name in ("ARIMA(1,1,1)", "Dates ARIMA(1,1,1) without is_rutab",
                        "Dates ARIMAX(1,1,1) with is_rutab"):
        use_exog = (model_name == "Dates ARIMAX(1,1,1) with is_rutab") or (
            model_name == "ARIMA(1,1,1)" and should_use_rutab_exog(history))
        if use_exog:
            fit = ARIMA(values, order=(1, 1, 1),
                        exog=history[["is_rutab"]].astype(float)).fit()
            future_exog = pd.DataFrame({"is_rutab": flags}, index=future_dates)
            raw = np.asarray(fit.forecast(steps=h, exog=future_exog), dtype=float)
        else:
            fit = ARIMA(values, order=(1, 1, 1)).fit()
            raw = np.asarray(fit.forecast(steps=h), dtype=float)
    elif model_name == "XGBoost":
        X_train, y_train = create_xgboost_training_data(history)
        if len(X_train) == 0:
            raise ValueError("Not enough history for XGBoost lag features.")
        model = XGBRegressor(n_estimators=100, max_depth=3, learning_rate=0.1,
                             objective="reg:squarederror", random_state=42, verbosity=0)
        model.fit(X_train, y_train)
        recursive = list(values.to_numpy(dtype=float))
        preds = []
        for date, flag in zip(future_dates, flags):
            row = [recursive[-lag] for lag in LAGS]
            row.extend([date.month, date.quarter, int(flag)])
            pred = float(model.predict(np.asarray([row], dtype=float))[0])
            preds.append(pred)
            recursive.append(pred)
        raw = np.asarray(preds, dtype=float)
    elif model_name == "Tuned ARIMA":
        order, _ = tune_arima_order(history, category, future_dates[0],
                                    clipping_rows, strategy="rolling_origin_expanding")
        if order is None:
            raise RuntimeError("All tuned ARIMA candidates failed.")
        if should_use_rutab_exog(history):
            fit = ARIMA(values, order=order,
                        exog=history[["is_rutab"]].astype(float)).fit()
            future_exog = pd.DataFrame({"is_rutab": flags}, index=future_dates)
            raw = np.asarray(fit.forecast(steps=h, exog=future_exog), dtype=float)
        else:
            fit = ARIMA(values, order=order).fit()
            raw = np.asarray(fit.forecast(steps=h), dtype=float)
    else:
        raise ValueError(f"Unknown model: {model_name}")

    return [validate_forecast(v, history, clipping_rows,
             evaluation_strategy="rolling_origin_expanding",
             stage="rolling_origin_test", category=category, model=model_name,
             forecast_date=d) for d, v in zip(future_dates, raw)]


def prior_year_flags(monthly, dates):
    """Professor's rule: future is_rutab comes from the same month one year earlier."""
    out = []
    for date in dates:
        prior = date - pd.DateOffset(years=1)
        if prior not in monthly.index:
            raise ValueError(f"Missing prior-year is_rutab for {date:%Y-%m} ({prior:%Y-%m}).")
        out.append(int(monthly.loc[prior, "is_rutab"]))
    return out


def rolling_origin_evaluation(monthly, category, selected_model, clipping_rows):
    """Dynamic origins; retain test targets at horizons 1–3 only."""
    rows = []
    origin_dates = [TRAIN_END_DATE, *TEST_DATES[:-1]]
    # Use the model selected from this category's expanding-window results.
    models = [selected_model]
    if category == "التمور":
        models.extend(["Dates ARIMA(1,1,1) without is_rutab",
                       "Dates ARIMAX(1,1,1) with is_rutab", "XGBoost"])
    models = list(dict.fromkeys(models))
    for origin in origin_dates:
        history = monthly.loc[:origin].copy()
        future_dates = pd.date_range(origin + pd.offsets.MonthBegin(1),
                                     TEST_DATES[-1], freq="MS")
        future_dates = future_dates[future_dates.isin(TEST_DATES)][:MAX_HORIZON]
        flags = prior_year_flags(monthly, future_dates)
        for model_name in models:
            try:
                preds = forecast_multi_step_for_rolling(
                    model_name, history, future_dates, flags, category, clipping_rows)
                for date, pred in zip(future_dates, preds):
                    rows.append({
                        "evaluation_strategy": "rolling_origin_expanding",
                        "category": category, "origin": origin, "date": date,
                        "horizon_months": (date.year-origin.year)*12+date.month-origin.month,
                        "model": model_name, "actual": float(monthly.loc[date, "actual"]),
                        "predicted": float(pred), "error": float(monthly.loc[date, "actual"])-float(pred),
                        "assumed_is_rutab": int(flags[list(future_dates).index(date)]),
                        "is_imputed": bool(monthly.loc[date, "is_imputed"]),
                    })
            except Exception as exc:
                # Do not silently substitute a different model in this evaluation.
                rows.append({"evaluation_strategy": "rolling_origin_expanding",
                             "category": category, "origin": origin, "date": None,
                             "horizon_months": None, "model": model_name,
                             "actual": np.nan, "predicted": np.nan, "error": np.nan,
                             "assumed_is_rutab": np.nan, "is_imputed": False, "failure": str(exc)})
    return rows


def rolling_horizon_metrics(rolling_df):
    """
    Official horizon-specific RMSEs from rolling-origin expanding-window
    backtesting. Use these RMSE_tons values for the professor's interval method.
    """
    rows=[]
    if rolling_df.empty:
        return pd.DataFrame(rows)
    valid=rolling_df.dropna(subset=["error"])
    for (category, model, horizon), group in valid.groupby(
            ["category", "model", "horizon_months"], sort=False):
        rmse=float(np.sqrt(np.mean(np.square(group["error"].to_numpy(dtype=float)))))
        rows.append({"category":category,"model":model,"horizon_months":int(horizon),
                     "n_observations":len(group),"RMSE_tons":rmse})
    return pd.DataFrame(rows)



# --------------------------------------------------
# 10A. VISUALIZATIONS
# --------------------------------------------------
def create_dataset3_plots(
    expanding_predictions,
    expanding_metrics,
    fixed_predictions,
    fixed_metrics,
    source_df,
):
    """
    Create actual-vs-forecast charts per category and MAPE comparisons
    for expanding-window and fixed-origin evaluation.
    """
    plots_dir = OUTPUT_DIR / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    categories = sorted(source_df[PRODUCT_COL].unique().tolist())
    strategies = [
        ("expanding_window", expanding_predictions, expanding_metrics),
        ("fixed_window", fixed_predictions, fixed_metrics),
    ]

    # Actual vs. forecast: one chart per category and strategy.
    for category in categories:
        monthly = prepare_product_series(source_df, category)
        actual_series = monthly["actual"]

        for strategy_name, predictions_df, _ in strategies:
            if predictions_df.empty:
                continue

            category_predictions = predictions_df[
                predictions_df["category"] == category
            ].copy()
            if category_predictions.empty:
                continue

            fig, ax = plt.subplots(figsize=(11, 6))

            train_actual = actual_series.loc[:TRAIN_END_DATE]
            test_actual = actual_series.loc[TEST_DATES]

            ax.plot(
                train_actual.index, train_actual.values,
                marker="o", linewidth=2, label="Training actual"
            )
            ax.plot(
                test_actual.index, test_actual.values,
                marker="o", linewidth=2, label="Test actual"
            )

            for model_name in [
                "Naive", "ARIMA(1,1,1)", "Holt", "XGBoost", "Tuned ARIMA"
            ]:
                model_rows = category_predictions[
                    category_predictions["model"] == model_name
                ].sort_values("date")
                valid = model_rows.dropna(subset=["predicted"])

                if not valid.empty:
                    ax.plot(
                        pd.to_datetime(valid["date"]),
                        valid["predicted"],
                        marker="x",
                        linestyle="--",
                        linewidth=1.5,
                        label=model_name,
                    )

            ax.axvline(
                TEST_DATES[0], linestyle=":", linewidth=1.5,
                label="Forecast evaluation starts"
            )
            ax.set_title(
                f"{category} — Actual vs. Forecast "
                f"({strategy_name.replace('_', ' ')})"
            )
            ax.set_xlabel("Month")
            ax.set_ylabel("Monthly quantity")
            ax.grid(True, alpha=0.3)
            ax.legend(loc="best", fontsize=8)
            fig.autofmt_xdate()
            fig.tight_layout()

            safe_category = re.sub(
                r"[^\w.-]+", "_", str(category), flags=re.UNICODE
            ).strip("_.") or "category"
            fig.savefig(
                plots_dir / (
                    f"{strategy_name}_forecast_vs_actual_{safe_category}.png"
                ),
                dpi=200,
                bbox_inches="tight",
            )
            if SHOW_PLOTS:
                plt.show()
            plt.close(fig)

    # MAPE comparison: average category-level MAPE, giving each category
    # equal weight. This is a visualization, not a replacement for CSV metrics.
    for strategy_name, _, metrics_df in strategies:
        if metrics_df.empty or "MAPE" not in metrics_df.columns:
            continue

        eligible = metrics_df[
            metrics_df["comparison_eligible"].astype(bool)
        ].dropna(subset=["MAPE"])
        if eligible.empty:
            continue

        summary = eligible.groupby("model", as_index=False)["MAPE"].mean()
        model_order = [
            "Naive", "ARIMA(1,1,1)", "Holt", "XGBoost", "Tuned ARIMA"
        ]
        summary["model"] = pd.Categorical(
            summary["model"], categories=model_order, ordered=True
        )
        summary = summary.sort_values("model")

        fig, ax = plt.subplots(figsize=(10, 6))
        ax.bar(summary["model"].astype(str), summary["MAPE"])
        ax.axhline(
            20, linestyle="--", linewidth=1.5, label="20% reference"
        )
        ax.axhline(
            30, linestyle=":", linewidth=1.5, label="30% reference"
        )
        ax.set_title(
            f"Model MAPE Comparison ({strategy_name.replace('_', ' ')})"
        )
        ax.set_xlabel("Forecasting model")
        ax.set_ylabel("Mean category-level MAPE (%)")
        ax.tick_params(axis="x", rotation=20)
        ax.grid(axis="y", alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(
            plots_dir / f"{strategy_name}_model_mape_comparison.png",
            dpi=200,
            bbox_inches="tight",
        )
        if SHOW_PLOTS:
            plt.show()
        plt.close(fig)

    print("Dataset 3 charts saved to:", plots_dir.resolve())



# --------------------------------------------------
# 10B. SELECTED-MODEL SUMMARY CHARTS
# --------------------------------------------------
# Final evaluation uses expanding-window results; approved models remain fixed.
SELECTED_CATEGORY_CONFIG = {
    name: {
        "aliases": CATEGORY_CATALOG[name]["aliases"],
    }
    for name in ("Feed", "Fruits", "Dates", "Vegetables")
}

CHART_CATEGORY_LABELS = {"Dates": "Dates (including Rutab)"}



def normalize_category_name(value):
    """Normalize Arabic/English category text for robust alias matching."""
    value = str(value).strip().lower()
    value = "".join(
        char for char in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(char)
    )
    value = value.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    value = value.replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[\s_\-]+", "", value)


def resolve_selected_categories(available_categories):
    """Match the four requested chart categories to the actual CSV labels."""
    normalized_available = {
        normalize_category_name(category): category
        for category in available_categories
    }
    resolved = {}

    for display_name, config in SELECTED_CATEGORY_CONFIG.items():
        match = None
        aliases = [normalize_category_name(alias) for alias in config["aliases"]]

        # Prefer exact matches.
        for alias in aliases:
            if alias in normalized_available:
                match = normalized_available[alias]
                break

        # Allow a category label to contain an alias, e.g. a longer Arabic label.
        if match is None:
            for normalized_name, original_name in normalized_available.items():
                if any(alias and alias in normalized_name for alias in aliases):
                    match = original_name
                    break

        if match is None:
            raise ValueError(
                f"Could not identify the '{display_name}' category in Dataset 3. "
                f"Available categories: {list(available_categories)}"
            )

        resolved[display_name] = match

    return resolved


def pick_best_model(eligible):
    """
    Highest accuracy wins. Models within ACCURACY_TIE_TOLERANCE of the best
    are tied; the simplest one (MODEL_PRIORITY order) is chosen.
    """
    top = eligible["Accuracy"].max()
    tied = eligible[
        eligible["Accuracy"] >= top - ACCURACY_TIE_TOLERANCE
    ].copy()
    tied["priority"] = tied["model"].map(
        lambda m: MODEL_PRIORITY.index(m) if m in MODEL_PRIORITY
        else len(MODEL_PRIORITY)
    )
    return tied.sort_values("priority").iloc[0]


def tick_label(display_name, extra=None):
    name = CHART_CATEGORY_LABELS.get(display_name, display_name)
    return f"{name}\n{extra}" if extra else name


def plot_before_after_chart(before_after_df, path):
    """Grouped bars: best model before improvement vs selected model after."""
    df = before_after_df.reset_index(drop=True)
    x = np.arange(len(df))
    width = 0.36

    fig, ax = plt.subplots(figsize=(12.5, 7.5))
    before_bars = ax.bar(
        x - width / 2, df["before_accuracy"], width,
        color="#9ecae1", edgecolor="#4a7ea8",
        label="Before: best of Naive / ARIMA(1,1,1) / Holt (fixed-origin)",
    )
    after_bars = ax.bar(
        x + width / 2, df["after_accuracy"], width,
        color="#31a354", edgecolor="#1c6b34",
        label="After: approved model (expanding window)",
    )

    low = min(0.0, float(np.nanmin(
        df[["before_accuracy", "after_accuracy"]].to_numpy()
    )))
    bottom = np.floor(low / 10) * 10
    ax.set_ylim(bottom, 112)

    for bars in (before_bars, after_bars):
        for bar in bars:
            value = bar.get_height()
            if np.isfinite(value):
                ax.annotate(
                    f"{value:.1f}%",
                    (bar.get_x() + bar.get_width() / 2, max(value, 0)),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=9,
                )

    for position, row in zip(x, df.itertuples()):
        change = row.change_pp
        if np.isfinite(change):
            ax.annotate(
                f"{change:+.1f} pp",
                (position, max(row.before_accuracy, row.after_accuracy, 0)),
                xytext=(0, 20), textcoords="offset points",
                ha="center", va="bottom", fontsize=10, fontweight="bold",
                color="#1c6b34" if change >= 0 else "#a32020",
            )

    labels = []
    for row in df.itertuples():
        if row.produce_category.startswith("Mean"):
            labels.append("Mean\n(unweighted)")
        else:
            labels.append(tick_label(row.produce_category))
    ax.set_xticks(x, labels)
    ax.set_ylabel("Average Accuracy Across Test Months (%)")
    ax.grid(axis="y", alpha=0.25)
    fig.legend(
        *ax.get_legend_handles_labels(), loc="upper center",
        bbox_to_anchor=(0.5, 0.925), ncol=2, fontsize=9, frameon=False,
    )

    fig.suptitle(
        "Best-Model Accuracy by Category: Before vs. After Improvement",
        fontsize=14, fontweight="bold", y=0.985,
    )
    ax.set_title(
        f"{CHART_DATASET_LABEL}, test months {TEST_DATES[0]:%b %Y}–{TEST_DATES[-1]:%b %Y}, "
        "accuracy = 100 − MAPE.",
        fontsize=10,
    )
    fig.text(
        0.5, 0.01,
        "Note: Before = best of 3 models (Naive, ARIMA(1,1,1), Holt) under fixed-origin evaluation. "
        "After = approved model from the existing 5 candidates\n"
        "(adds XGBoost and Tuned ARIMA with p, d, q ≤ 1) under expanding-window evaluation, "
        "negative forecasts set to 0. Different model sets and evaluation designs.\n"
        f"{SELECTION_BASIS_NOTE} Not evidence of statistical superiority. "
        "Mean gives each category equal weight.",
        ha="center", va="bottom", fontsize=8.5, color="#444444",
    )
    fig.tight_layout(rect=(0, 0.12, 1, 0.9))
    fig.savefig(path, dpi=200, bbox_inches="tight")
    if SHOW_PLOTS:
        plt.show()
    plt.close(fig)


def plot_naive_vs_selected_chart(line_df, path):
    """Grouped bars: Naive baseline vs. selected best model per category."""
    df = line_df.reset_index(drop=True)
    x = np.arange(len(df))
    width = 0.36

    fig, ax = plt.subplots(figsize=(11.5, 7))
    naive_bars = ax.bar(
        x - width / 2, df["naive_baseline_accuracy"], width,
        color="#bdbdbd", edgecolor="#6e6e6e", label="Naive Baseline",
    )
    selected_bars = ax.bar(
        x + width / 2, df["selected_model_accuracy"], width,
        color="#31a354", edgecolor="#1c6b34", label="Selected Model",
    )

    low = min(0.0, float(np.nanmin(
        df[["naive_baseline_accuracy", "selected_model_accuracy"]].to_numpy()
    )))
    ax.set_ylim(np.floor(low / 10) * 10, 108)

    for bars in (naive_bars, selected_bars):
        for bar in bars:
            value = bar.get_height()
            if np.isfinite(value):
                ax.annotate(
                    f"{value:.1f}%",
                    (bar.get_x() + bar.get_width() / 2, max(value, 0)),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=9,
                )

    labels = [
        tick_label(row.produce_category, row.selected_model)
        for row in df.itertuples()
    ]

    ax.set_xticks(x, labels)
    ax.set_ylabel("Average Accuracy Across Test Months (%)")
    ax.set_xlabel("Produce Category (selected model shown under the name)")
    ax.grid(axis="y", alpha=0.25)
    fig.legend(
        *ax.get_legend_handles_labels(), loc="upper center",
        bbox_to_anchor=(0.5, 0.925), ncol=2, fontsize=10, frameon=False,
    )

    fig.suptitle(
        "Naive Baseline vs. Selected Model by Produce Category",
        fontsize=14, fontweight="bold", y=0.985,
    )
    ax.set_title(
        f"{CHART_DATASET_LABEL}, test months {TEST_DATES[0]:%b %Y}–{TEST_DATES[-1]:%b %Y}, "
        "accuracy = 100 − MAPE.",
        fontsize=10,
    )
    fig.text(
        0.5, 0.01,
        "Expanding-window evaluation (repeated one-month-ahead forecasts); negative forecasts set to 0.\n"
        f"{SELECTION_BASIS_NOTE} Not evidence of statistical superiority.",
        ha="center", va="bottom", fontsize=8.5, color="#444444",
    )
    fig.tight_layout(rect=(0, 0.07, 1, 0.9))
    fig.savefig(path, dpi=200, bbox_inches="tight")
    if SHOW_PLOTS:
        plt.show()
    plt.close(fig)


def create_selected_model_summary_charts(expanding_metrics, fixed_metrics):
    """
    Save:
    1. A grouped bar chart: best model before improvement (Naive/ARIMA(1,1,1)/
       Holt, fixed-origin) vs. selected model after improvement (expanding
       window, five candidates), both on the processed dataset, with the
       change in points.
    2. A grouped bar chart: Naive baseline vs. selected model (expanding window).
    The approved model of each category is retained. Experimental rankings
    are saved separately for manual review.
    """
    plots_dir = OUTPUT_DIR / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    available_categories = set(expanding_metrics["category"].dropna().unique())
    resolved_categories = resolve_selected_categories(sorted(available_categories))

    line_rows = []        # Naive vs. selected model (expanding window)
    before_after_rows = []

    for display_name, actual_category in resolved_categories.items():

        # ---- expanding window (final evaluation) ----
        exp_rows = expanding_metrics[
            expanding_metrics["category"] == actual_category
        ]
        exp_eligible = exp_rows[
            exp_rows["comparison_eligible"].astype(bool)
        ].dropna(subset=["Accuracy"])

        if exp_eligible.empty:
            raise ValueError(
                f"No valid expanding-window accuracy values for {display_name}."
            )

        best_row = exp_eligible.loc[exp_eligible["model"].eq(ACTIVE_MODELS[actual_category])].iloc[0]

        naive_rows = exp_eligible[exp_eligible["model"] == "Naive"]
        if naive_rows.empty:
            raise ValueError(
                f"Naive Baseline accuracy is unavailable for {display_name}."
            )

        line_rows.append({
            "produce_category": display_name,
            "source_category": actual_category,
            "evaluation_window": EXPANDING,
            "selected_model": best_row["model"],
            "naive_baseline_accuracy": float(naive_rows.iloc[0]["Accuracy"]),
            "selected_model_accuracy": float(best_row["Accuracy"]),
        })

        # ---- fixed-origin, 3 original models (the "Before" bars) ----
        fixed_rows = fixed_metrics[
            fixed_metrics["category"] == actual_category
        ]
        fixed_eligible = fixed_rows[
            fixed_rows["comparison_eligible"].astype(bool)
            & fixed_rows["model"].isin(BEFORE_MODELS)
        ].dropna(subset=["Accuracy"])

        if fixed_eligible.empty:
            raise ValueError(
                f"No valid fixed-origin accuracy for {display_name}."
            )

        before_row = pick_best_model(fixed_eligible)

        before_after_rows.append({
            "produce_category": display_name,
            "source_category": actual_category,
            "before_evaluation": FIXED,
            "before_model": before_row["model"],
            "before_accuracy": float(before_row["Accuracy"]),
            "after_evaluation": EXPANDING,
            "after_model": best_row["model"],
            "after_accuracy": float(best_row["Accuracy"]),
            "change_pp": float(best_row["Accuracy"] - before_row["Accuracy"]),
        })

    line_df = pd.DataFrame(line_rows)
    before_after_df = pd.DataFrame(before_after_rows)

    # Unweighted mean: every category has equal weight.
    mean_before = before_after_df["before_accuracy"].mean()
    mean_after = before_after_df["after_accuracy"].mean()
    before_after_plot_df = pd.concat([
        before_after_df,
        pd.DataFrame([{
            "produce_category": "Mean (unweighted)",
            "source_category": "",
            "before_evaluation": FIXED,
            "before_model": "",
            "before_accuracy": mean_before,
            "after_evaluation": EXPANDING,
            "after_model": "",
            "after_accuracy": mean_after,
            "change_pp": mean_after - mean_before,
        }]),
    ], ignore_index=True)

    plot_before_after_chart(
        before_after_plot_df,
        plots_dir / "dataset3_before_after_best_model_accuracy_bar.png",
    )
    plot_naive_vs_selected_chart(
        line_df,
        plots_dir / "dataset3_naive_vs_selected_best_model_bar.png",
    )

    # Save the exact values used to build the charts for transparency/review.
    line_df.to_csv(
        OUTPUT_DIR / "dataset3_naive_vs_selected_model_accuracy.csv",
        index=False,
        encoding="utf-8-sig",
    )
    before_after_plot_df.to_csv(
        OUTPUT_DIR / "dataset3_before_after_best_model_accuracy.csv",
        index=False,
        encoding="utf-8-sig",
    )

    print("Selected-model summary charts saved:")
    print(" -", plots_dir / "dataset3_before_after_best_model_accuracy_bar.png")
    print(" -", plots_dir / "dataset3_naive_vs_selected_best_model_bar.png")
    print("Baseline vs selected-model summary (expanding window):")
    print(line_df.round(3).to_string(index=False))
    print("Before vs after (before = fixed-origin, after = expanding window):")
    print(before_after_plot_df.round(3).to_string(index=False))
    print("Note:", SELECTION_BASIS_NOTE)


# --------------------------------------------------
# 11. MAIN
# --------------------------------------------------
AUDIT_PATH = None

def main(data_path=None, output_dir=None, audit_path=None):
    global DATA_PATH, OUTPUT_DIR, AUDIT_PATH, START_DATE, TRAIN_END_DATE, TEST_DATES, INITIAL_TRAIN_SIZE, ACTIVE_MODELS
    DATA_PATH = Path(data_path) if data_path is not None else HERE.parent / "data" / "quantities_and_prices_cleaned_for_forecasting.csv"
    OUTPUT_DIR = Path(output_dir) if output_dir is not None else HERE / "results_dataset3"
    default_audit = DATA_PATH.parent / "quantities_and_prices_missing_audit.csv"
    AUDIT_PATH = Path(audit_path) if audit_path is not None else (default_audit if default_audit.exists() else None)
    df = load_data()
    resolved = resolve_selected_categories(df[PRODUCT_COL].unique())
    if len(set(resolved.values())) != 4 or len(df[PRODUCT_COL].unique()) != 4:
        raise ValueError("Expected exactly four categories.")
    dates = pd.date_range(df["date"].min(), df["date"].max(), freq="MS")
    INITIAL_TRAIN_SIZE = int(np.floor(len(dates) * TRAIN_RATIO + 0.5))
    if INITIAL_TRAIN_SIZE < 12 or len(dates) - INITIAL_TRAIN_SIZE < MAX_HORIZON:
        raise ValueError("Insufficient history for the existing three-month evaluation.")
    START_DATE, TRAIN_END_DATE = dates[0], dates[INITIAL_TRAIN_SIZE - 1]
    TEST_DATES = dates[INITIAL_TRAIN_SIZE:]
    ACTIVE_MODELS = {category: APPROVED_MODELS[name] for name, category in resolved.items()}
    for category in resolved.values():
        prepare_product_series(df, category)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    review_rows = []

    all_predictions = []
    all_metrics = []
    all_selected_orders = []
    all_validation_scores = []
    all_failures = []
    all_clipping = []
    rolling_origin_rows = []

    fixed_predictions = []
    fixed_metrics = []
    fixed_selected_orders = []
    fixed_validation_scores = []
    fixed_failures = []

    categories = sorted(df[PRODUCT_COL].unique().tolist())

    print("Dataset 3 Forecasting")
    print("Data file:", DATA_PATH)
    print("Categories:", categories)
    print("ARIMA candidate orders:", len(ARIMA_ORDERS))
    print("Training:", START_DATE.date(), "to", TRAIN_END_DATE.date())
    print("Testing:", TEST_DATES[0].date(), "to", TEST_DATES[-1].date())

    for category in categories:
        print(f"\nProcessing: {category}")
        try:
            monthly = prepare_product_series(df, category)

            # Final expanding-window evaluation.
            predictions, metrics, orders, scores, failures, clipped = (
                forecast_product(monthly, category)
            )
            all_predictions.extend(predictions)
            all_metrics.extend(metrics)
            all_selected_orders.extend(orders)
            all_validation_scores.extend(scores)
            all_failures.extend(failures)
            all_clipping.extend(clipped)

            # Retain the approved model and report experimental rankings separately.
            category_metrics = pd.DataFrame(metrics)
            eligible_metrics = category_metrics[
                category_metrics["comparison_eligible"].astype(bool)
            ].dropna(subset=["Accuracy"])
            if eligible_metrics.empty:
                raise ValueError(
                    f"No valid expanding-window accuracy values for {category}."
                )
            candidate = pick_best_model(eligible_metrics)["model"]
            selected_model = ACTIVE_MODELS[category]
            review_rows.append({"category": category, "approved_model": selected_model,
                                "experimental_best_model": candidate})
            rolling_origin_rows.extend(
                rolling_origin_evaluation(
                    monthly, category, selected_model, all_clipping
                )
            )

            # Supplementary fixed-origin evaluation across the full test period.
            (f_predictions, f_metrics, f_orders, f_scores, f_failures,
             f_clipped) = forecast_product_fixed_window(monthly, category)
            fixed_predictions.extend(f_predictions)
            fixed_metrics.extend(f_metrics)
            fixed_selected_orders.extend(f_orders)
            fixed_validation_scores.extend(f_scores)
            fixed_failures.extend(f_failures)
            all_clipping.extend(f_clipped)

            print("Expanding-window and fixed-window evaluations completed.")
        except Exception as exc:
            print(f"Skipped {category}: {exc}")
            all_failures.append({
                "category": category,
                "forecast_date": None,
                "model": "PRODUCT_SETUP",
                "error": str(exc),
                "fallback": "",
            })
            fixed_failures.append({
                "category": category,
                "forecast_date": None,
                "model": "PRODUCT_SETUP",
                "error": str(exc),
                "fallback": "",
            })

    pd.DataFrame(review_rows).to_csv(OUTPUT_DIR / "dataset3_model_review.csv", index=False, encoding="utf-8-sig")
    # Expanding-window outputs (final evaluation).
    predictions_df = pd.DataFrame(all_predictions)
    metrics_df = pd.DataFrame(all_metrics)
    orders_df = pd.DataFrame(all_selected_orders)
    validation_df = pd.DataFrame(all_validation_scores)
    failures_df = pd.DataFrame(all_failures)

    predictions_df.to_csv(
        OUTPUT_DIR / "dataset3_forecast_predictions.csv",
        index=False, encoding="utf-8-sig"
    )
    metrics_df.to_csv(
        OUTPUT_DIR / "dataset3_forecast_metrics.csv",
        index=False, encoding="utf-8-sig"
    )
    orders_df.to_csv(
        OUTPUT_DIR / "dataset3_selected_arima_orders.csv",
        index=False, encoding="utf-8-sig"
    )
    validation_df.to_csv(
        OUTPUT_DIR / "dataset3_arima_validation_scores_all_8.csv",
        index=False, encoding="utf-8-sig"
    )
    failures_df.to_csv(
        OUTPUT_DIR / "dataset3_model_failures_and_fallbacks.csv",
        index=False, encoding="utf-8-sig"
    )

    # Fixed-origin outputs (supplementary), kept separate from the files above.
    fixed_predictions_df = pd.DataFrame(fixed_predictions)
    fixed_metrics_df = pd.DataFrame(fixed_metrics)
    fixed_orders_df = pd.DataFrame(fixed_selected_orders)
    fixed_validation_df = pd.DataFrame(fixed_validation_scores)
    fixed_failures_df = pd.DataFrame(fixed_failures)

    create_dataset3_plots(
        predictions_df, metrics_df, fixed_predictions_df,
        fixed_metrics_df, df
    )

    fixed_predictions_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_window_predictions.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_metrics_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_window_metrics.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_orders_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_window_selected_arima_orders.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_validation_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_window_arima_validation_scores.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_failures_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_window_failures_and_fallbacks.csv",
        index=False, encoding="utf-8-sig"
    )

    # Fixed-origin horizon metrics are intentionally not used for prediction intervals.
    # Official horizon-specific RMSEs are calculated from rolling-origin results below.

    # Official rolling-origin expanding-window horizon evaluation.
    rolling_df = pd.DataFrame(rolling_origin_rows)
    rolling_df.to_csv(OUTPUT_DIR / "dataset3_rolling_origin_predictions.csv",
                      index=False, encoding="utf-8-sig")
    rolling_metrics_df = rolling_horizon_metrics(rolling_df)
    rolling_metrics_df.to_csv(OUTPUT_DIR / "dataset3_rolling_origin_horizon_metrics.csv",
                              index=False, encoding="utf-8-sig")

    # Every negative prediction that was set to zero.
    clipping_df = pd.DataFrame(all_clipping, columns=CLIPPING_COLUMNS)
    clipping_df.to_csv(
        OUTPUT_DIR / "dataset3_negative_predictions_clipped_to_zero.csv",
        index=False, encoding="utf-8-sig"
    )

    comparison_df = create_window_strategy_comparison(
        metrics_df, fixed_metrics_df
    )
    comparison_df.to_csv(
        OUTPUT_DIR / "dataset3_window_strategy_comparison.csv",
        index=False, encoding="utf-8-sig"
    )

    # Summary charts last: they also read the original CSV, so a missing
    # original file cannot stop the evaluation outputs above from being saved.
    # (before/after grouped bars and Naive vs. selected model)
    create_selected_model_summary_charts(metrics_df, fixed_metrics_df)

    print("\nForecasting finished.")
    print("\nExpanding-window metrics:")
    if not metrics_df.empty:
        print(metrics_df.round(3).to_string(index=False))
    print("\nFixed-origin metrics:")
    if not fixed_metrics_df.empty:
        print(fixed_metrics_df.round(3).to_string(index=False))
    print("\nWindow strategy comparison:")
    if not comparison_df.empty:
        print(comparison_df.round(3).to_string(index=False))
    print("\nSaved results to:", OUTPUT_DIR)
    if len(review_rows) != 4:
        raise RuntimeError("Incomplete category evaluation; do not store forecasts.")
    for category, model in ACTIVE_MODELS.items():
        rows = metrics_df.loc[(metrics_df["category"] == category) & (metrics_df["model"] == model)]
        horizons = rolling_metrics_df.loc[(rolling_metrics_df["category"] == category) & (rolling_metrics_df["model"] == model)]
        if rows.empty or not rows["comparison_eligible"].all() or rows["naive_fallback_months"].any() or not np.isfinite(rows["MAPE"]).all() or set(horizons["horizon_months"]) != {1, 2, 3}:
            raise RuntimeError(f"Incomplete approved-model evaluation for {category}; do not store forecasts.")
        if not rolling_df.loc[(rolling_df["category"] == category) & (rolling_df["model"] == model), "error"].notna().all():
            raise RuntimeError(f"Rolling-origin failure for {category}; do not store forecasts.")


if __name__ == "__main__":
    main()