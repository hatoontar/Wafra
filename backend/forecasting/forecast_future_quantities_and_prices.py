"""
Wafra - Dataset 3: future monthly forecasts (separate from the model evaluation)
================================================================================

This script does NOT change the evaluation scripts or their results. It only
uses the models and strategies you already selected:

    Feed        Holt            expanding window
    Fruits      XGBoost         expanding window
    Dates       Tuned ARIMA     expanding window
    Vegetables  Tuned ARIMA     expanding window

What it does
------------
For every category it fits the selected model ONCE on the training window and
forecasts the next HORIZON_MONTHS months, starting with the month AFTER the
last month in the data. The forecast origin is read from the data (it is not
a hard-coded date).

Training window used for the final fit
    expanding window : all months in the data
    fixed 12 months  : the latest 12 months in the data

IMPORTANT: what these forecasts are and are not
-----------------------------------------------
* Your evaluation tested the models 1 to 3 months ahead (Sep-Nov 2023).
  Expanding-window categories were tested one month at a time, with the
  new actual value added after every step. In the future there are no new
  actual values, so every forecast here is MULTI-STEP. The evaluation MAE
  therefore does not describe the error of these forecasts.
* Months beyond VALIDATED_HORIZON are marked within_validated_horizon = False.
  The app should show them as lower reliability.
* The models have no real seasonal component (15 months = one yearly cycle).
* These are forecasts, never actual values. Months between the last actual
  month and today are NOT filled in. Nothing is invented or set to zero.

Non-negativity (professor's rule)
---------------------------------
A finite negative forecast is set to 0; the original value is kept in
raw_forecast and negative_raw = True. The lower 80% bound is clipped at 0 too;
upper bounds are not changed. NON_NEGATIVE_MODE = "clip" is the default.
"flag_only" leaves values unchanged (for inspection only).

Dates and is_rutab (same rules as forecast_quantities_and_prices_final.py)
-------------------------------------------------------------------------
* ARIMA gets is_rutab as an extra input (exog) only when the flag has both
  0 and 1 inside the training window. For Dates (all months in the data) it does.
* XGBoost always has is_rutab as the last feature (constant 0 for the
  other categories), exactly like the evaluation script.
* For future months the flag is not known. Use the is_rutab value from the
  same calendar month in the previous year, matching the rolling-origin evaluation.

Output folder (new):
    future_forecasts_dataset3/
        future_forecasts.csv           one row per category and forecast month
        Evaluation is run separately by evaluate_selected_category_models.py.
        data_quality_warnings.csv      months that look incomplete (see below)
        forecast_failures.csv          a model that fails is NOT replaced by Naive
        charts/                        history + forecasts for each category

Nothing is written to Neon here. Loading into the database comes after the
table design is approved.

Install:  pip install pandas numpy statsmodels xgboost matplotlib
Run (from the backend folder):
    python forecasting/forecast_future_quantities_and_prices.py
"""

import itertools
import re
import unicodedata
import warnings
warnings.filterwarnings("ignore")

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from xgboost import XGBRegressor

if __package__:
    from .category_catalog import CATEGORY_CATALOG
else:
    from category_catalog import CATEGORY_CATALOG


# ============================================================
# 1. SETTINGS
# ============================================================

HERE = Path(__file__).resolve().parent

# The evaluation file: columns year, month, category, quantity, is_rutab
DATA_CANDIDATES = [
    HERE.parent / "data" / "quantities_and_prices_cleaned_for_forecasting.csv",
]

OUTPUT_DIR = HERE / "future_forecasts_dataset3"
CHARTS_DIR = OUTPUT_DIR / "charts"
EVALUATION_RESULTS_DIR = HERE / "results_dataset3"   # original research (read only)
APPLICATION_EVALUATION_DIR = HERE / "application_evaluation_dataset3"
ROLLING_RMSE_FILE = APPLICATION_EVALUATION_DIR / "dataset3_rolling_origin_horizon_metrics.csv"

HORIZON_MONTHS = 3         # how many months to generate after the last data month
VALIDATED_HORIZON = 3      # the evaluation tested at most 3 months ahead
INTERVAL_Z = 1.28          # approximately 80% prediction interval
N_FIXED_WINDOW = 12        # "fixed 12 months" strategy
N_EVAL_TRAIN = 12          # evaluation training window (Sep 2022 - Aug 2023)
N_EVAL_TEST = 3            # evaluation test window (Sep - Nov 2023)
LAGS = [1, 2, 3]
INITIAL_VALIDATION_SIZE = 8   # Tuned ARIMA internal validation (same as the evaluation script)

# p, d, q <= 1: the 8 candidate orders of the evaluation script
ARIMA_ORDERS = list(itertools.product(range(2), repeat=3))

NON_NEGATIVE_MODE = "clip"        # professor's rule: finite negative forecast -> 0 (raw value kept)
# Future is_rutab uses the same calendar month from the previous year.

INCOMPLETE_MONTH_RATIO = 0.35     # warn if a month is below 35% of the category median

XGB_PARAMS = {
    "n_estimators": 100,
    "max_depth": 3,
    "learning_rate": 0.1,
    "objective": "reg:squarederror",
    "random_state": 42,
    "verbosity": 0,
}

# The selected models (already decided; not repeated here). Category labels are
# matched to the file with the same alias rule as the evaluation script.
SELECTED = {
    "Feed": {
        "aliases": CATEGORY_CATALOG["Feed"]["aliases"],
        "model": "Holt", "strategy": "expanding",
    },
    "Fruits": {
        "aliases": CATEGORY_CATALOG["Fruits"]["aliases"],
        "model": "XGBoost", "strategy": "expanding",
    },
    "Dates": {
        "aliases": CATEGORY_CATALOG["Dates"]["aliases"],
        "model": "Tuned ARIMA", "strategy": "expanding",
    },
    "Vegetables": {
        "aliases": CATEGORY_CATALOG["Vegetables"]["aliases"],
        "model": "Tuned ARIMA", "strategy": "expanding",
    },
}


# ============================================================
# 2. LOAD AND CHECK THE DATA
# ============================================================

def find_data_path():

    for path in DATA_CANDIDATES:
        if path.exists():
            return path

    raise FileNotFoundError(
        "The cleaned Dataset 3 file was not found. Looked in:\n  "
        + "\n  ".join(str(p) for p in DATA_CANDIDATES)
    )


def load_monthly(input_file=None):
    """One national total per category per month, plus the is_rutab flag."""

    path = find_data_path() if input_file is None else Path(input_file)

    print(f"Input file: {path}")

    df = pd.read_csv(path, encoding="utf-8-sig")

    df.columns = df.columns.astype(str).str.strip()

    english = ["year", "month", "category", "quantity", "is_rutab", "is_imputed"]

    if not all(c in df.columns for c in english):
        raise ValueError(
            f"Unknown file layout in {path.name}. Columns found: {list(df.columns)}"
        )

    df = df[english].copy()

    for col in ["year", "month", "quantity", "is_rutab", "is_imputed"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    if df[english[0:2] + ["quantity", "is_rutab", "is_imputed"]].isna().any().any():
        raise ValueError("Missing or invalid numeric values found.")

    if not df["month"].between(1, 12).all():
        raise ValueError("Invalid month values found.")

    if not df["is_rutab"].isin([0, 1]).all():
        raise ValueError("is_rutab must contain only 0 or 1.")

    if not df["is_imputed"].isin([0, 1]).all():
        raise ValueError("is_imputed must contain only 0 or 1.")

    if (df["quantity"] < 0).any():
        raise ValueError("The data contains negative quantities.")

    df["category"] = df["category"].astype(str).str.strip()

    df["date"] = pd.to_datetime(
        dict(year=df["year"].astype(int), month=df["month"].astype(int), day=1)
    )

    monthly = (
        df.groupby(["date", "category"], as_index=False)
        .agg(demand=("quantity", "sum"), is_rutab=("is_rutab", "max"),
             is_imputed=("is_imputed", "max"))
    )

    return monthly


def normalize_name(value):
    """Same normalisation as the evaluation script, for alias matching."""

    value = str(value).strip().lower()

    value = "".join(
        ch for ch in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(ch)
    )

    value = value.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    value = value.replace("ة", "ه").replace("ى", "ي")

    return re.sub(r"[\s_\-]+", "", value)


def resolve_categories(available):
    """Map Feed / Fruits / Dates / Vegetables to the labels used in the file."""

    normalized = {normalize_name(c): c for c in available}

    resolved = {}

    for name, info in SELECTED.items():

        aliases = [normalize_name(a) for a in info["aliases"]]

        match = next((normalized[a] for a in aliases if a in normalized), None)

        if match is None:
            match = next(
                (orig for norm, orig in normalized.items()
                 if any(a and a in norm for a in aliases)),
                None,
            )

        if match is None:
            raise ValueError(
                f"Could not find '{name}' in the data. Available: {sorted(available)}"
            )

        resolved[name] = match

    return resolved


def get_series(monthly, label):
    """Complete monthly series of one category. Missing months are never filled or guessed."""

    cat = monthly[monthly["category"] == label].set_index("date").sort_index()

    expected = pd.date_range(cat.index.min(), cat.index.max(), freq="MS")

    gone = expected.difference(cat.index)

    if len(gone) > 0:
        raise ValueError(
            f"'{label}' is missing {len(gone)} month(s): "
            + ", ".join(m.strftime("%Y-%m") for m in gone)
            + ". Missing months are not filled with zero or guessed."
        )

    if (cat["demand"] < 0).any():
        raise ValueError(f"'{label}' has negative quantities.")

    y = cat["demand"].astype(float).asfreq("MS")
    x = cat["is_rutab"].astype(int).asfreq("MS")

    return y, x


def data_quality_rows(name, label, y):
    """Warn (never change anything) about months far below the category median."""

    median = float(y.median())

    rows = []

    for month, value in y.items():

        if value < INCOMPLETE_MONTH_RATIO * median:

            rows.append({
                "category": label,
                "category_en": name,
                "month": month.strftime("%Y-%m"),
                "quantity": float(value),
                "category_median": median,
                "ratio_to_median": float(value / median),
                "warning": "far below the median: possible incomplete month",
            })

    return rows


# ============================================================
# 3. MULTI-STEP FORECASTS WITH THE SELECTED MODELS
# ============================================================
# Each function fits ONCE on the window it is given and returns
# (forecast, lower_80, upper_80); lower/upper are None when the model has none.

def future_index(y, horizon):

    return pd.date_range(
        y.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS"
    )


def future_rutab_flags(x, horizon):
    """Use the same calendar month from the previous year, as in evaluation."""

    months = future_index(x, horizon)
    flags = []

    for month in months:
        prior_year_month = month - pd.DateOffset(years=1)

        if prior_year_month not in x.index:
            raise ValueError(
                f"Missing prior-year is_rutab for {month:%Y-%m} "
                f"({prior_year_month:%Y-%m})."
            )

        flags.append(int(x.loc[prior_year_month]))

    return np.asarray(flags, dtype=float)


def holt_multi(y, horizon):
    """Holt: additive trend, no seasonality (same settings as the evaluation)."""

    fit = ExponentialSmoothing(y, trend="add", seasonal=None).fit()

    return np.asarray(fit.forecast(horizon), dtype=float), None, None


def uses_exog(x):
    """Same rule as the evaluation: is_rutab only if both 0 and 1 occur in the window."""

    return x.nunique() > 1


def arima_multi(y, x, horizon, order=(1, 1, 1), future_flags=None):
    """ARIMA(order). Default trend rule of statsmodels (no constant when d > 0)."""

    exog_fit = exog_future = None

    if uses_exog(x):

        exog_fit = x.to_frame("is_rutab").astype(float)

        flags = (
            future_rutab_flags(x, horizon)
            if future_flags is None else np.asarray(future_flags, dtype=float)
        )
        exog_future = pd.DataFrame(
            {"is_rutab": flags},
            index=future_index(y, horizon),
        )

    fit = ARIMA(y, exog=exog_fit, order=order).fit()

    result = fit.get_forecast(steps=horizon, exog=exog_future)

    mean = np.asarray(result.predicted_mean, dtype=float)

    interval = np.asarray(result.conf_int(alpha=0.05), dtype=float)

    return mean, interval[:, 0], interval[:, 1]


def arima_one_step(y, x, order, validation_flag):
    """One-step ARIMA forecast using the prior-year flag, or plain ARIMA if unavailable."""

    exog_fit = exog_future = None

    if validation_flag is not None and uses_exog(x):

        exog_fit = x.to_frame("is_rutab").astype(float)

        exog_future = pd.DataFrame(
            {"is_rutab": [float(validation_flag)]}, index=future_index(y, 1)
        )

    fit = ARIMA(y, exog=exog_fit, order=order).fit()

    return float(np.asarray(fit.forecast(steps=1, exog=exog_future))[0])


def select_arima_order(y, x):
    """
    Same rule as the evaluation script: compare the 8 orders by expanding-window
    validation MAPE inside the given window (first INITIAL_VALIDATION_SIZE months
    are the initial training part). Negative validation predictions are set to 0,
    an order that fails is skipped, ties go to the simpler order (lower p+d+q).
    """

    if len(y) <= INITIAL_VALIDATION_SIZE:
        raise ValueError("Not enough observations for internal ARIMA validation.")

    scores = []

    for order in ARIMA_ORDERS:

        actuals, predictions = [], []

        try:

            for i in range(INITIAL_VALIDATION_SIZE, len(y)):

                prior_date = y.index[i] - pd.DateOffset(years=1)
                x_hist = x.iloc[:i]
                validation_flag = int(x_hist.loc[prior_date]) if prior_date in x_hist.index else None
                prediction = arima_one_step(y.iloc[:i], x_hist, order, validation_flag)

                if not np.isfinite(prediction):
                    raise ValueError("Invalid forecast value.")

                actuals.append(float(y.iloc[i]))
                predictions.append(max(prediction, 0.0))

        except Exception:
            continue

        actuals = np.asarray(actuals, dtype=float)
        predictions = np.asarray(predictions, dtype=float)

        nonzero = actuals != 0

        if not nonzero.any():
            continue

        mape = float(np.mean(np.abs((actuals[nonzero] - predictions[nonzero]) / actuals[nonzero])) * 100)

        if np.isfinite(mape):
            scores.append((mape, sum(order), order))

    if not scores:
        raise ValueError("No ARIMA order could be validated.")

    scores.sort(key=lambda item: (item[0], item[1]))

    return scores[0][2]


def tuned_arima_multi(y, x, horizon, future_flags=None):
    """Tuned ARIMA: select the order on the window, fit it once, forecast the horizon."""

    return arima_multi(y, x, horizon, order=select_arima_order(y, x),
                        future_flags=future_flags)


def xgb_multi(y, x, horizon, future_flags=None):
    """
    XGBoost has only a one-step model with the evaluation features:
    lag 1, lag 2, lag 3, month, quarter, is_rutab (is_rutab for every category).
    For several months ahead it is applied RECURSIVELY: every forecast becomes
    the lag input of the next one, so errors accumulate.
    """

    values = list(y.values.astype(float))
    dates = y.index
    flags = x.values

    rows, targets = [], []

    for i in range(max(LAGS), len(values)):

        row = [values[i - lag] for lag in LAGS]
        row.extend([dates[i].month, dates[i].quarter, flags[i]])

        rows.append(row)
        targets.append(values[i])

    if len(rows) == 0:
        raise ValueError("XGBoost needs more than 3 months of history.")

    model = XGBRegressor(**XGB_PARAMS)

    model.fit(np.array(rows, dtype=float), np.array(targets, dtype=float))

    future_flags = (future_rutab_flags(x, horizon) if future_flags is None
                    else np.asarray(future_flags, dtype=float))

    predictions = []

    for step, date in enumerate(future_index(y, horizon)):

        new = [values[-lag] for lag in LAGS]
        new.extend([date.month, date.quarter, future_flags[step]])

        prediction = float(model.predict(np.array([new], dtype=float))[0])

        predictions.append(prediction)

        values.append(prediction)   # recursive step: the forecast becomes a lag

    return np.asarray(predictions, dtype=float), None, None


def forecast_with_model(model_name, y, x, horizon, future_flags=None):

    if model_name == "Holt":
        return holt_multi(y, horizon)

    if model_name == "ARIMA(1,1,1)":
        return arima_multi(y, x, horizon, future_flags=future_flags)

    if model_name == "XGBoost":
        return xgb_multi(y, x, horizon, future_flags=future_flags)

    if model_name == "Tuned ARIMA":
        return tuned_arima_multi(y, x, horizon, future_flags=future_flags)

    raise ValueError(f"Unknown model: {model_name}")


def training_window(strategy, y, x):
    """Window of the final fit for each strategy."""

    if strategy == "expanding":
        return y, x

    if strategy == "fixed_12":
        return y.iloc[-N_FIXED_WINDOW:], x.iloc[-N_FIXED_WINDOW:]

    raise ValueError(f"Unknown strategy: {strategy}")


# ============================================================
# 4. NON-NEGATIVITY (decision pending)
# ============================================================

def apply_non_negativity(raw, lower=None, upper=None):
    """
    The single place for the non-negativity approach.

    "flag_only": values unchanged (negatives are flagged by the caller).
    "clip"     : temporary, negatives set to 0.
    A final approach (for example a transformation inside the models) would
    be added here or in the model functions above, once it is agreed.
    """

    raw = np.asarray(raw, dtype=float)

    if NON_NEGATIVE_MODE == "flag_only":
        return raw.copy(), lower, upper

    if NON_NEGATIVE_MODE == "clip":

        clipped_lower = None if lower is None else np.maximum(lower, 0.0)

        return np.maximum(raw, 0.0), clipped_lower, upper

    raise ValueError("NON_NEGATIVE_MODE must be 'flag_only' or 'clip'.")


# ============================================================
# 5. FUTURE FORECASTS
# ============================================================


def load_selected_model_rmse(rmse_file=None):
    """Load the selected models' horizon-specific rolling-origin RMSE values."""

    rmse_file = ROLLING_RMSE_FILE if rmse_file is None else Path(rmse_file)
    if not rmse_file.exists():
        raise FileNotFoundError(
            f"Rolling-origin RMSE file not found: {rmse_file}"
        )

    metrics = pd.read_csv(rmse_file, encoding="utf-8-sig")
    required = {"category", "model", "horizon_months", "RMSE_tons"}
    if not required.issubset(metrics.columns):
        raise ValueError(
            "Rolling-origin RMSE file has unexpected columns: "
            f"{list(metrics.columns)}"
        )

    return metrics


def selected_model_interval_rmse(metrics, label, model_name, horizon):
    """Calculate the effective RMSE for one category and forecast horizon."""

    selected = metrics[
        (metrics["category"] == label)
        & (metrics["model"] == model_name)
    ].set_index("horizon_months")["RMSE_tons"]

    required_horizons = set(range(1, horizon + 1))
    if not required_horizons.issubset(set(selected.index.astype(int))):
        raise ValueError(
            f"Missing rolling-origin RMSE for {label}, {model_name}, "
            f"horizons 1 to {horizon}."
        )

    rmse_1 = float(selected.loc[1])
    rmse_h = float(selected.loc[horizon])
    return max(rmse_1 * np.sqrt(horizon), rmse_h)


def make_rows(name, label, info, y_all, y_fit, x_fit, origin, generated_at, rolling_metrics, imputed_fit):

    if info["model"] == "Tuned ARIMA":
        # Reuse the tested application validation logic, without running evaluation again.
        if __package__:
            from .evaluate_selected_category_models import select_order
        else:
            from evaluate_selected_category_models import select_order
        history = pd.DataFrame({"actual": y_fit, "is_rutab": x_fit,
                                "is_imputed": imputed_fit})
        raw, _, _ = arima_multi(y_fit, x_fit, HORIZON_MONTHS,
                                order=select_order(history))
    else:
        raw, _, _ = forecast_with_model(
            info["model"], y_fit, x_fit, HORIZON_MONTHS
        )

    if not np.all(np.isfinite(raw)):
        raise ValueError("The model returned a non-finite forecast.")

    final, _, _ = apply_non_negativity(raw)

    effective_rmses = [
        selected_model_interval_rmse(
            rolling_metrics, label, info["model"], step
        )
        for step in range(1, HORIZON_MONTHS + 1)
    ]
    lower_out = np.maximum(
        final - INTERVAL_Z * np.asarray(effective_rmses, dtype=float), 0.0
    )
    upper_out = final + INTERVAL_Z * np.asarray(effective_rmses, dtype=float)

    flags = future_rutab_flags(x_fit, HORIZON_MONTHS)

    months = future_index(y_all, HORIZON_MONTHS)

    rows = []

    for step, month in enumerate(months, start=1):

        rows.append({
            "category": label,
            "category_en": name,
            "forecast_month": month.strftime("%Y-%m-%d"),
            "horizon_step": step,
            "prediction_horizon_days": 30 * step,
            "forecast_value": float(final[step - 1]),
            "raw_forecast": float(raw[step - 1]),
            "negative_raw": bool(raw[step - 1] < 0),
            "lower_80": float(lower_out[step - 1]),
            "upper_80": float(upper_out[step - 1]),
            "effective_RMSE_tons": float(effective_rmses[step - 1]),
            "within_validated_horizon": step <= VALIDATED_HORIZON,
            "model": info["model"],
            "strategy": info["strategy"],
            "uses_is_rutab": bool(
                uses_exog(x_fit)
                and info["model"] in ("ARIMA(1,1,1)", "Tuned ARIMA", "XGBoost")
            ),
            "assumed_is_rutab": float(flags[step - 1]),
            "rutab_future_flag_rule": "same_calendar_month_previous_year",
            "training_start": y_fit.index[0].strftime("%Y-%m-%d"),
            "training_end": y_fit.index[-1].strftime("%Y-%m-%d"),
            "n_training_months": len(y_fit),
            "forecast_origin": origin.strftime("%Y-%m-%d"),
            "non_negative_mode": NON_NEGATIVE_MODE,
            "is_forecast": True,
            "generated_at": generated_at,
        })

    return rows


# ============================================================
# 6. REPLICATE THE EVALUATION OF THE SELECTED MODELS
# ============================================================

def replicate_evaluation(name, label, info, y, x):
    """
    Re-run Sep-Nov 2023 for the SELECTED model with the functions above, using
    the evaluation protocol of the category:
      expanding : one month at a time, the actual value is added after each step
      fixed_12  : fit on Sep 2022 - Aug 2023, forecast 3 steps ahead
    The numbers should equal your evaluation results (no Naive fallback here).
    """

    y_train, x_train = y.iloc[:N_EVAL_TRAIN], x.iloc[:N_EVAL_TRAIN]

    test_y = y.iloc[N_EVAL_TRAIN:N_EVAL_TRAIN + N_EVAL_TEST]

    if info["strategy"] == "fixed_12":

        predicted, _, _ = forecast_with_model(
            info["model"], y_train, x_train, len(test_y)
        )

    else:

        predicted = []

        for k in range(len(test_y)):

            y_hist = y.iloc[:N_EVAL_TRAIN + k]
            x_hist = x.iloc[:N_EVAL_TRAIN + k]

            assumed_test_flag = future_rutab_flags(x_hist, 1)
            step_forecast, _, _ = forecast_with_model(
                info["model"], y_hist, x_hist, 1,
                future_flags=assumed_test_flag,
            )

            predicted.append(float(step_forecast[0]))

    predicted = np.asarray(predicted, dtype=float)

    return pd.DataFrame({
        "category": label,
        "category_en": name,
        "model": info["model"],
        "strategy": info["strategy"],
        "month": [m.strftime("%Y-%m") for m in test_y.index],
        "replicated_forecast": predicted,
        "actual": test_y.values.astype(float),
        "abs_error": np.abs(test_y.values.astype(float) - predicted),
    })


def compare_with_evaluation_results(check):
    """Compare with results_dataset3/*.csv if those files exist (read only)."""

    files = {
        "expanding": EVALUATION_RESULTS_DIR / "dataset3_forecast_predictions.csv",
        "fixed_12": EVALUATION_RESULTS_DIR / "dataset3_fixed_12_month_predictions.csv",
    }

    check = check.copy()

    check["evaluation_file_forecast"] = np.nan
    check["difference"] = np.nan
    check["evaluation_used_naive_fallback"] = pd.Series([None] * len(check), index=check.index, dtype=object)
    check["matches_evaluation"] = pd.Series(["evaluation file not found"] * len(check), index=check.index, dtype=object)

    for strategy, path in files.items():

        if not path.exists():
            continue

        ev = pd.read_csv(path, encoding="utf-8-sig")

        ev["month"] = pd.to_datetime(ev["date"]).dt.strftime("%Y-%m")

        for idx, row in check[check["strategy"] == strategy].iterrows():

            hit = ev[
                (ev["category"] == row["category"])
                & (ev["model"] == row["model"])
                & (ev["month"] == row["month"])
            ]

            if hit.empty:
                check.loc[idx, "matches_evaluation"] = "row not found in evaluation file"
                continue

            value = float(hit["predicted"].iloc[0])

            diff = float(row["replicated_forecast"] - value)

            check.loc[idx, "evaluation_file_forecast"] = value
            check.loc[idx, "difference"] = diff
            check.loc[idx, "evaluation_used_naive_fallback"] = bool(
                hit["naive_fallback_used"].iloc[0]
            )
            check.loc[idx, "matches_evaluation"] = (
                "yes" if abs(diff) < 1e-6 * max(1.0, abs(value)) else "NO"
            )

    return check


# ============================================================
# 7. CHARTS
# ============================================================

def make_chart(name, info, y, forecast_rows, charts_dir=CHARTS_DIR):
    """Future forecast only (no history), styled like the app's market-forecast card."""

    import matplotlib

    matplotlib.use("Agg")

    import matplotlib.pyplot as plt
    from matplotlib.dates import date2num, num2date
    from scipy.interpolate import PchipInterpolator

    GREEN = "#4CAF50"

    df = pd.DataFrame(forecast_rows)

    dates = pd.to_datetime(df["forecast_month"])

    values = df["forecast_value"].to_numpy(dtype=float)

    x_num = date2num(dates)

    smooth_x = np.linspace(x_num[0], x_num[-1], 300)

    smooth_y = PchipInterpolator(x_num, values)(smooth_x)   # passes through every forecast, no overshoot

    fig, ax = plt.subplots(figsize=(8, 4.5))

    ax.plot(num2date(smooth_x), smooth_y, color=GREEN, linewidth=2.5, solid_capstyle="round")

    ax.plot(dates, values, linestyle="none", marker="o", markersize=6, color=GREEN)

    ax.set_ylim(0, values.max() * 1.15)

    ax.set_xticks(dates)
    ax.set_xticklabels([d.strftime("%b\n%Y") for d in dates], fontsize=8)

    ax.grid(axis="y", color="#CCCCCC", linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)

    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)

    ax.tick_params(axis="both", length=0)

    origin = pd.to_datetime(df["forecast_origin"].iloc[0])

    ax.set_title(
        f"{name}: forecast for the next {len(df)} months\n"
        f"Based on data up to {origin:%B %Y}",
        fontsize=12,
    )

    ax.set_ylabel("Forecast quantity")

    plt.tight_layout()

    fig.savefig(Path(charts_dir) / f"future_forecast_{name}.png", dpi=150)

    plt.close(fig)


# ============================================================
# 8. RUN
# ============================================================

def main(input_file=None, rmse_file=None, output_dir=None):

    output_dir = OUTPUT_DIR if output_dir is None else Path(output_dir)
    charts_dir = output_dir / "charts"

    if NON_NEGATIVE_MODE not in ("flag_only", "clip"):
        raise ValueError("NON_NEGATIVE_MODE must be 'flag_only' or 'clip'.")

    output_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)

    print("WAFRA - DATASET 3 FUTURE MONTHLY FORECASTS")
    print("=" * 70)
    print(f"Output folder: {output_dir}")
    print(f"Horizon: {HORIZON_MONTHS} months | tested horizon: {VALIDATED_HORIZON} months")
    print(f"Non-negativity mode: {NON_NEGATIVE_MODE} | future is_rutab: same month previous year")
    print("=" * 70)

    monthly = load_monthly(input_file)
    rolling_metrics = load_selected_model_rmse(rmse_file)

    labels = resolve_categories(monthly["category"].unique())

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    all_rows, failures, summary, quality = [], [], [], []

    for name, info in SELECTED.items():

        label = labels[name]

        print("\n" + "-" * 70)
        print(f"{name} ({label}): {info['model']}, {info['strategy']}")

        y, x = get_series(monthly, label)

        origin = y.index[-1]

        print(f"Data: {y.index[0]:%Y-%m} to {origin:%Y-%m} ({len(y)} months)")

        y_fit, x_fit = training_window(info["strategy"], y, x)

        print(f"Training window: {y_fit.index[0]:%Y-%m} to {y_fit.index[-1]:%Y-%m} "
              f"({len(y_fit)} months)")

        warn_rows = data_quality_rows(name, label, y)

        quality.extend(warn_rows)

        for w in warn_rows:
            print(f"DATA WARNING: {w['month']} = {w['quantity']:.0f} "
                  f"({w['ratio_to_median']:.0%} of the median)")

        try:
            imputed_fit = monthly.loc[monthly["category"] == label].set_index("date")["is_imputed"].reindex(y_fit.index)
            rows = make_rows(name, label, info, y, y_fit, x_fit, origin, generated_at, rolling_metrics, imputed_fit)
        except Exception as exc:

            failures.append({
                "category": label, "category_en": name, "model": info["model"],
                "reason": f"{type(exc).__name__}: {exc}",
            })

            print(f"FAILED (left empty, not replaced by Naive): {exc}")

            continue

        all_rows.extend(rows)

        negatives = sum(r["negative_raw"] for r in rows)

        first, last = rows[0]["forecast_month"][:7], rows[-1]["forecast_month"][:7]

        print(f"Forecast months: {first} to {last}")
        print("Values:", np.round([r["forecast_value"] for r in rows], 1))

        if negatives:
            print(f"WARNING: {negatives} negative raw forecast(s) "
                  f"(mode = {NON_NEGATIVE_MODE}).")

        summary.append({
            "Category": name, "Model": info["model"], "Strategy": info["strategy"],
            "Origin": f"{origin:%Y-%m}", "First month": first, "Last month": last,
            "Negative raw": negatives,
        })

        try:
            make_chart(name, info, y, rows, charts_dir)
        except Exception as exc:
            print(f"Chart skipped: {exc}")

    forecasts = pd.DataFrame(all_rows)

    failed = pd.DataFrame(
        failures, columns=["category", "category_en", "model", "reason"]
    )

    quality_df = pd.DataFrame(
        quality,
        columns=["category", "category_en", "month", "quantity",
                 "category_median", "ratio_to_median", "warning"],
    )

    quality_df.to_csv(output_dir / "data_quality_warnings.csv", index=False, encoding="utf-8-sig")
    failed.to_csv(output_dir / "forecast_failures.csv", index=False, encoding="utf-8-sig")
    if failures:
        raise RuntimeError("Category forecast generation failed; see forecast_failures.csv.")
    forecasts.to_csv(output_dir / "future_forecasts.csv", index=False, encoding="utf-8-sig")

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(pd.DataFrame(summary).to_string(index=False))

    if not quality_df.empty:
        print(f"\n{len(quality_df)} month(s) look incomplete: see data_quality_warnings.csv")

    print("\nFiles saved:")
    print("- future_forecasts.csv")
    print("- data_quality_warnings.csv")
    print("- forecast_failures.csv")
    print("- charts/")

    print("\nThese are forecasts from data ending in "
          f"{pd.DataFrame(summary)['Origin'].iloc[0] if summary else 'n/a'}. "
          "They are not actual values and are not validated beyond "
          f"{VALIDATED_HORIZON} months.")


if __name__ == "__main__":
    main()