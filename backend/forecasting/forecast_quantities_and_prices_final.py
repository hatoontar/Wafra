"""
Dataset 3 Forecasting
Professor-aligned expanding-window comparison:
1. Naive
2. ARIMA(1,1,1) / ARIMAX when is_rutab varies
3. Holt Linear Trend
4. XGBoost
5. Additional ARIMA comparison: all 20 (p,d,q) orders with p+d+q <= 3

Initial training: September 2022 - August 2023 (12 months)
Testing: September - November 2023 (3 months), one-step-ahead expanding window.

ARIMA order selection uses internal expanding-window validation on the
history available at each forecast step. Test-month actuals are never used
to select the order.
"""

from pathlib import Path
import itertools
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")


# --------------------------------------------------
# 1. PATHS AND SETTINGS
# --------------------------------------------------
HERE = Path(__file__).resolve().parent
DATA_PATH = HERE.parent / "data" / "quantities_and_prices_cleaned_for_forecasting.csv"
OUTPUT_DIR = HERE / "results_dataset3"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

YEAR_COL = "year"
MONTH_COL = "month"
PRODUCT_COL = "category"
TARGET_COL = "quantity"
RUTAB_COL = "is_rutab"

START_DATE = pd.Timestamp("2022-09-01")
TRAIN_END_DATE = pd.Timestamp("2023-08-01")
TEST_DATES = pd.date_range("2023-09-01", periods=3, freq="MS")

INITIAL_TRAIN_SIZE = 12
INITIAL_VALIDATION_SIZE = 8
LAGS = [1, 2, 3]

# All non-negative integer (p,d,q) combinations satisfying p+d+q <= 3.
ARIMA_ORDERS = [
    order
    for order in itertools.product(range(4), repeat=3)
    if sum(order) <= 3
]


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

    # Restrict to the agreed 15-month study period.
    df = df[
        (df["date"] >= START_DATE)
        & (df["date"] <= TEST_DATES[-1])
    ].copy()

    # National monthly aggregation. This also combines regular dates and
    # Rutab into one dates target. is_rutab=1 if Rutab was recorded that month.
    df = (
        df.groupby(["date", PRODUCT_COL], as_index=False)
        .agg(
            actual=(TARGET_COL, "sum"),
            is_rutab=(RUTAB_COL, "max"),
        )
    )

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

    if len(product_df) != 15:
        raise ValueError(
            f"{product_name}: expected 15 monthly observations, "
            f"found {len(product_df)}."
        )

    return product_df[["actual", "is_rutab"]]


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
# 5. FORECAST VALIDATION AND FALLBACK
# --------------------------------------------------
def naive_forecast(history):
    """Professor's Naive method: repeat the last observed value."""
    return float(history["actual"].iloc[-1])


def validate_forecast(value, history):
    """
    Reject non-finite or negative forecasts.
    Use the professor's Naive forecast as the fallback.
    """
    value = float(value)
    if not np.isfinite(value) or value < 0:
        raise ValueError(f"Invalid forecast value: {value}")
    return value


def forecast_with_fallback(model_name, forecast_function, history,
                           failure_rows, category, forecast_date):
    """Run a model; if it fails or returns an invalid value, use Naive."""
    try:
        prediction = validate_forecast(forecast_function(), history)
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
    in the training history. Future flag uses the carry-forward assumption.
    """
    values = history["actual"].astype(float)

    if should_use_rutab_exog(history):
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


# --------------------------------------------------
# 7. SELECT ARIMA ORDER USING INTERNAL VALIDATION MAPE
# --------------------------------------------------
def tune_arima_order(history, category, forecast_date):
    """
    Compare all 20 orders using expanding-window validation.
    Only history available before forecast_date is used.
    Validation future is_rutab is carried forward from inner training.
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
            future_flag = int(inner_train["is_rutab"].iloc[-1])

            try:
                prediction = fit_arima_and_forecast(
                    inner_train, order, future_flag, history.index[validation_index]
                )
                prediction = validate_forecast(prediction, inner_train)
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
# 9. EXPANDING-WINDOW FORECASTING
# --------------------------------------------------
def forecast_product(monthly, product_name):
    history = monthly.loc[:TRAIN_END_DATE].copy()
    test = monthly.loc[TEST_DATES].copy()

    if len(history) != INITIAL_TRAIN_SIZE or len(test) != 3:
        raise ValueError(
            f"{product_name}: expected 12 training and 3 test observations."
        )

    model_names = [
        "Naive", "ARIMA(1,1,1)", "Holt", "XGBoost", "Tuned ARIMA"
    ]
    predictions = {name: [] for name in model_names}
    fallback_flags = {name: [] for name in model_names}
    selected_orders = []
    validation_score_rows = []
    failure_rows = []

    for test_date in TEST_DATES:
        future_flag = int(history["is_rutab"].iloc[-1])

        # Naive
        predictions["Naive"].append(naive_forecast(history))
        fallback_flags["Naive"].append(False)

        # Fixed ARIMA(1,1,1), with Naive fallback on failure/invalid output.
        pred, used_fallback = forecast_with_fallback(
            "ARIMA(1,1,1)",
            lambda: fit_arima_and_forecast(
                history, (1, 1, 1), future_flag, test_date
            ),
            history, failure_rows, product_name, test_date
        )
        predictions["ARIMA(1,1,1)"].append(pred)
        fallback_flags["ARIMA(1,1,1)"].append(used_fallback)

        # Holt, with Naive fallback on failure/invalid output.
        pred, used_fallback = forecast_with_fallback(
            "Holt",
            lambda: holt_forecast(history),
            history, failure_rows, product_name, test_date
        )
        predictions["Holt"].append(pred)
        fallback_flags["Holt"].append(used_fallback)

        # XGBoost follows the professor's original behavior:
        # Naive fallback only when there is insufficient lag history.
        try:
            xgb_prediction = xgboost_forecast(
                history, test_date, future_flag
            )
            xgb_prediction = validate_forecast(xgb_prediction, history)
            predictions["XGBoost"].append(xgb_prediction)
            fallback_flags["XGBoost"].append(False)
        except Exception as exc:
            xgb_training_rows, _ = create_xgboost_training_data(history)
            if len(xgb_training_rows) == 0:
                xgb_prediction = naive_forecast(history)
                predictions["XGBoost"].append(xgb_prediction)
                fallback_flags["XGBoost"].append(True)
                failure_rows.append({
                    "category": product_name,
                    "forecast_date": test_date,
                    "model": "XGBoost",
                    "error": str(exc),
                    "fallback": "Naive (insufficient lag history)",
                })
            else:
                predictions["XGBoost"].append(np.nan)
                fallback_flags["XGBoost"].append(False)
                failure_rows.append({
                    "category": product_name,
                    "forecast_date": test_date,
                    "model": "XGBoost",
                    "error": str(exc),
                    "fallback": "None - prediction failed",
                })

        # Additional tuned ARIMA comparison.
        best_order = None
        scores = []
        try:
            best_order, scores = tune_arima_order(
                history, product_name, test_date
            )
            validation_score_rows.extend(scores)
            if best_order is None:
                raise RuntimeError("All 20 ARIMA orders failed internal validation.")
            tuned_prediction = fit_arima_and_forecast(
                history, best_order, future_flag, test_date
            )
            tuned_prediction = validate_forecast(
                tuned_prediction, history
            )
            tuned_fallback = False
            selected_orders.append({
                "category": product_name,
                "forecast_date": test_date,
                "selected_order": str(best_order),
                "fallback_used": False,
            })
        except Exception as exc:
            # Keep the professor-aligned Naive fallback for model failure.
            tuned_prediction = naive_forecast(history)
            tuned_fallback = True
            selected_orders.append({
                "category": product_name,
                "forecast_date": test_date,
                "selected_order": (
                    f"{best_order} - final fit failed; Naive fallback"
                    if best_order is not None
                    else "No valid order; Naive fallback"
                ),
                "fallback_used": True,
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
                "category": product_name,
                "date": date,
                "model": model_name,
                "actual": actual,
                "predicted": predicted,
                "naive_fallback_used": bool(fallback_used),
            })

        # All model predictions should cover all three test months.
        if len(predicted_values) == 3 and np.isfinite(predicted_values).all():
            metrics = calculate_metrics(actual_values, predicted_values)
            metric_rows.append({
                "category": product_name,
                "model": model_name,
                **metrics,
                "successful_test_months": 3,
                "naive_fallback_months": int(sum(model_fallbacks)),
                "comparison_eligible": True,
            })
        else:
            metric_rows.append({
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
    )



# --------------------------------------------------
# 10. FIXED-ORIGIN 12-MONTH TRAINING / 3-MONTH TEST
# --------------------------------------------------
def forecast_product_fixed_window(monthly, product_name):
    """
    Fixed-origin evaluation:
    - Fit using only Sep 2022-Aug 2023 (12 observations).
    - Forecast Sep-Nov 2023 without adding test actuals to training.
    - Multi-step models use their own forecast path, not test actuals.
    """
    history = monthly.loc[:TRAIN_END_DATE].copy()
    test = monthly.loc[TEST_DATES].copy()

    if len(history) != INITIAL_TRAIN_SIZE or len(test) != 3:
        raise ValueError(
            f"{product_name}: expected 12 training and 3 test observations."
        )

    actual_values = test["actual"].to_numpy(dtype=float)
    future_flag = int(history["is_rutab"].iloc[-1])
    future_flags = [future_flag] * len(TEST_DATES)

    model_names = [
        "Naive", "ARIMA(1,1,1)", "Holt", "XGBoost", "Tuned ARIMA"
    ]
    predictions = {}
    fallback_flags = {}
    failure_rows = []
    selected_orders = []
    validation_score_rows = []

    # Naive: repeat the last observed training value at every horizon.
    predictions["Naive"] = [naive_forecast(history)] * 3
    fallback_flags["Naive"] = [False] * 3

    # Fixed ARIMA(1,1,1): one fit, three-step forecast from the fixed origin.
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
                fitted.forecast(steps=3, exog=exog_future), dtype=float
            )
        else:
            fitted = ARIMA(values, order=(1, 1, 1)).fit()
            raw = np.asarray(fitted.forecast(steps=3), dtype=float)

        if len(raw) != 3 or not np.isfinite(raw).all() or (raw < 0).any():
            raise ValueError(f"Invalid fixed ARIMA forecasts: {raw}")
        predictions["ARIMA(1,1,1)"] = raw.tolist()
        fallback_flags["ARIMA(1,1,1)"] = [False] * 3
    except Exception as exc:
        predictions["ARIMA(1,1,1)"] = [naive_forecast(history)] * 3
        fallback_flags["ARIMA(1,1,1)"] = [True] * 3
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "ARIMA(1,1,1)", "error": str(exc),
            "fallback": "Naive for all 3 horizons",
        })

    # Holt: fit once to the fixed 12-month history and forecast 3 steps.
    try:
        fitted_holt = ExponentialSmoothing(
            history["actual"].astype(float),
            trend="add", seasonal=None
        ).fit()
        raw = np.asarray(fitted_holt.forecast(3), dtype=float)
        if len(raw) != 3 or not np.isfinite(raw).all() or (raw < 0).any():
            raise ValueError(f"Invalid fixed Holt forecasts: {raw}")
        predictions["Holt"] = raw.tolist()
        fallback_flags["Holt"] = [False] * 3
    except Exception as exc:
        predictions["Holt"] = [naive_forecast(history)] * 3
        fallback_flags["Holt"] = [True] * 3
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "Holt", "error": str(exc),
            "fallback": "Naive for all 3 horizons",
        })

    # XGBoost: train once; recursively feed its own predictions into lag features.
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

        for future_date in TEST_DATES:
            features = [recursive_values[-lag] for lag in LAGS]
            features.extend([
                future_date.month, future_date.quarter, future_flag
            ])
            prediction = float(
                xgb_model.predict(np.asarray([features]))[0]
            )
            if not np.isfinite(prediction) or prediction < 0:
                raise ValueError(
                    f"Invalid recursive XGBoost forecast for {future_date:%Y-%m}: "
                    f"{prediction}"
                )
            xgb_predictions.append(prediction)
            xgb_fallbacks.append(False)
            recursive_values.append(prediction)

        predictions["XGBoost"] = xgb_predictions
        fallback_flags["XGBoost"] = xgb_fallbacks
    except Exception as exc:
        # As agreed: Naive fallback only if there are insufficient lag rows.
        if "X_train" not in locals() or len(X_train) == 0:
            predictions["XGBoost"] = [naive_forecast(history)] * 3
            fallback_flags["XGBoost"] = [True] * 3
            fallback_name = "Naive (insufficient lag history)"
        else:
            existing = xgb_predictions + [np.nan] * (3 - len(xgb_predictions))
            predictions["XGBoost"] = existing
            fallback_flags["XGBoost"] = [False] * 3
            fallback_name = "None - prediction failed"
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "XGBoost", "error": str(exc),
            "fallback": fallback_name,
        })

    # Tuned ARIMA: select once using only the initial 12 months, then forecast 3 steps.
    best_order = None
    try:
        best_order, scores = tune_arima_order(
            history, product_name, TEST_DATES[0]
        )
        validation_score_rows.extend(scores)
        if best_order is None:
            raise RuntimeError(
                "All 20 ARIMA orders failed internal validation."
            )

        values = history["actual"].astype(float)
        if should_use_rutab_exog(history):
            exog_train = history[["is_rutab"]].astype(float)
            exog_future = pd.DataFrame(
                {"is_rutab": future_flags}, index=TEST_DATES
            )
            tuned_fit = ARIMA(
                values, order=best_order, exog=exog_train
            ).fit()
            raw = np.asarray(
                tuned_fit.forecast(steps=3, exog=exog_future), dtype=float
            )
        else:
            tuned_fit = ARIMA(values, order=best_order).fit()
            raw = np.asarray(tuned_fit.forecast(steps=3), dtype=float)

        if len(raw) != 3 or not np.isfinite(raw).all() or (raw < 0).any():
            raise ValueError(f"Invalid fixed Tuned ARIMA forecasts: {raw}")

        predictions["Tuned ARIMA"] = raw.tolist()
        fallback_flags["Tuned ARIMA"] = [False] * 3
        for forecast_date in TEST_DATES:
            selected_orders.append({
                "category": product_name,
                "forecast_date": forecast_date,
                "selected_order": str(best_order),
                "fallback_used": False,
            })
    except Exception as exc:
        predictions["Tuned ARIMA"] = [naive_forecast(history)] * 3
        fallback_flags["Tuned ARIMA"] = [True] * 3
        for forecast_date in TEST_DATES:
            selected_orders.append({
                "category": product_name,
                "forecast_date": forecast_date,
                "selected_order": (
                    f"{best_order} - fixed-origin fit failed; Naive fallback"
                    if best_order is not None
                    else "No valid order; Naive fallback"
                ),
                "fallback_used": True,
            })
        failure_rows.append({
            "category": product_name, "forecast_date": "all_test_months",
            "model": "Tuned ARIMA", "error": str(exc),
            "fallback": "Naive for all 3 horizons",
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
                "evaluation_strategy": "fixed_12_month",
                "category": product_name,
                "date": date,
                "model": model_name,
                "actual": actual,
                "predicted": predicted,
                "naive_fallback_used": bool(fallback_used),
            })

        if len(predicted_values) == 3 and np.isfinite(predicted_values).all():
            metrics = calculate_metrics(actual_values, predicted_values)
            metric_rows.append({
                "evaluation_strategy": "fixed_12_month",
                "category": product_name,
                "model": model_name,
                **metrics,
                "successful_test_months": 3,
                "naive_fallback_months": int(sum(flags)),
                "comparison_eligible": True,
            })
        else:
            metric_rows.append({
                "evaluation_strategy": "fixed_12_month",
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
        validation_score_rows, failure_rows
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
        "MAPE": "fixed_12_month_MAPE",
        "comparison_eligible": "fixed_comparison_eligible",
    })
    comparison = expanding.merge(fixed, on=["category", "model"], how="outer")
    comparison["better_strategy"] = np.where(
        comparison["expanding_window_MAPE"].isna()
        | comparison["fixed_12_month_MAPE"].isna(),
        "Not comparable",
        np.where(
            comparison["expanding_window_MAPE"] < comparison["fixed_12_month_MAPE"],
            "Expanding-window",
            np.where(
                comparison["fixed_12_month_MAPE"] < comparison["expanding_window_MAPE"],
                "Fixed 12-month",
                "Tie",
            ),
        ),
    )
    comparison["fixed_minus_expanding_MAPE"] = (
        comparison["fixed_12_month_MAPE"]
        - comparison["expanding_window_MAPE"]
    )
    return comparison



# --------------------------------------------------
# 11. MAIN
# --------------------------------------------------
def main():
    df = load_data()

    all_predictions = []
    all_metrics = []
    all_selected_orders = []
    all_validation_scores = []
    all_failures = []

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
        print(f"\\nProcessing: {category}")
        try:
            monthly = prepare_product_series(df, category)

            # Existing expanding-window evaluation.
            predictions, metrics, orders, scores, failures = forecast_product(
                monthly, category
            )
            all_predictions.extend(predictions)
            all_metrics.extend(metrics)
            all_selected_orders.extend(orders)
            all_validation_scores.extend(scores)
            all_failures.extend(failures)

            # New fixed-origin 12-month training / 3-month test evaluation.
            f_predictions, f_metrics, f_orders, f_scores, f_failures = (
                forecast_product_fixed_window(monthly, category)
            )
            fixed_predictions.extend(f_predictions)
            fixed_metrics.extend(f_metrics)
            fixed_selected_orders.extend(f_orders)
            fixed_validation_scores.extend(f_scores)
            fixed_failures.extend(f_failures)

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

    # Existing expanding-window outputs (same filenames and structure).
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
        OUTPUT_DIR / "dataset3_arima_validation_scores_all_20.csv",
        index=False, encoding="utf-8-sig"
    )
    failures_df.to_csv(
        OUTPUT_DIR / "dataset3_model_failures_and_fallbacks.csv",
        index=False, encoding="utf-8-sig"
    )

    # New fixed-origin outputs, kept separate from the original files.
    fixed_predictions_df = pd.DataFrame(fixed_predictions)
    fixed_metrics_df = pd.DataFrame(fixed_metrics)
    fixed_orders_df = pd.DataFrame(fixed_selected_orders)
    fixed_validation_df = pd.DataFrame(fixed_validation_scores)
    fixed_failures_df = pd.DataFrame(fixed_failures)

    fixed_predictions_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_12_month_predictions.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_metrics_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_12_month_metrics.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_orders_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_12_month_selected_arima_orders.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_validation_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_12_month_arima_validation_scores.csv",
        index=False, encoding="utf-8-sig"
    )
    fixed_failures_df.to_csv(
        OUTPUT_DIR / "dataset3_fixed_12_month_failures_and_fallbacks.csv",
        index=False, encoding="utf-8-sig"
    )

    comparison_df = create_window_strategy_comparison(
        metrics_df, fixed_metrics_df
    )
    comparison_df.to_csv(
        OUTPUT_DIR / "dataset3_window_strategy_comparison.csv",
        index=False, encoding="utf-8-sig"
    )

    print("\\nForecasting finished.")
    print("\\nExpanding-window metrics:")
    if not metrics_df.empty:
        print(metrics_df.round(3).to_string(index=False))
    print("\\nFixed 12-month metrics:")
    if not fixed_metrics_df.empty:
        print(fixed_metrics_df.round(3).to_string(index=False))
    print("\\nWindow strategy comparison:")
    if not comparison_df.empty:
        print(comparison_df.round(3).to_string(index=False))
    print("\\nSaved results to:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
