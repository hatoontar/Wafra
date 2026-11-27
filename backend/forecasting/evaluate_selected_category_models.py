"""Application-only evaluation of the four previously selected category models."""
from pathlib import Path
import logging
import numpy as np
import pandas as pd

if __package__:
    from . import forecast_future_quantities_and_prices as models
else:
    import forecast_future_quantities_and_prices as models

HERE = Path(__file__).resolve().parent
DATA_PATH = HERE.parent / 'data' / 'quantities_and_prices_cleaned_for_forecasting.csv'
OUTPUT_DIR = HERE / 'application_evaluation_dataset3'


def select_order(history):
    # Same eight orders, initial eight months, MAPE and complexity tie-break.
    scores = []
    for order in models.ARIMA_ORDERS:
        actuals, predictions = [], []
        try:
            for i in range(models.INITIAL_VALIDATION_SIZE, len(history)):
                if history['is_imputed'].iloc[i] or history['actual'].iloc[i] == 0:
                    continue
                inner_history = history.iloc[:i]
                prior_date = history.index[i] - pd.DateOffset(years=1)
                validation_flag = (int(inner_history.loc[prior_date, 'is_rutab'])
                                   if prior_date in inner_history.index else None)
                pred = models.arima_one_step(
                    history['actual'].iloc[:i], history['is_rutab'].iloc[:i],
                    order, validation_flag)
                if not np.isfinite(pred):
                    raise ValueError('Non-finite ARIMA prediction')
                actuals.append(history['actual'].iloc[i])
                predictions.append(max(0., pred))
        except Exception:
            continue
        if actuals:
            a = np.asarray(actuals)
            mape = np.mean(np.abs((a - predictions) / a)) * 100
            scores.append((mape, sum(order), order))
    if not scores:
        raise ValueError('No ARIMA order could be validated.')
    return min(scores, key=lambda s: (s[0], s[1]))[2]


def predict(model, history, flags):
    y, x = history['actual'], history['is_rutab']
    if model == 'Tuned ARIMA':
        raw, _, _ = models.arima_multi(y, x, len(flags),
                                      order=select_order(history), future_flags=flags)
    else:
        raw, _, _ = models.forecast_with_model(model, y, x, len(flags), future_flags=flags)
    raw = np.asarray(raw, dtype=float)
    if len(raw) != len(flags) or not np.isfinite(raw).all():
        raise ValueError('Invalid forecast path.')
    return np.maximum(raw, 0), raw


def metrics(rows):
    valid = rows.loc[rows['is_imputed'] == 0]
    error = valid['actual'] - valid['predicted']
    nonzero = valid.loc[valid['actual'] != 0]
    mape = (100 * ((nonzero['actual'] - nonzero['predicted']) / nonzero['actual']).abs().mean())
    return dict(MAE=error.abs().mean(), RMSE=np.sqrt((error ** 2).mean()),
                MAPE=mape, Accuracy=100-mape,
                ConfidenceScore=max(0., 1-mape/100) if pd.notna(mape) else np.nan,
                n_observations=len(valid), n_mape_observations=len(nonzero))


def evaluate(input_file=DATA_PATH, output_dir=OUTPUT_DIR):
    df = pd.read_csv(input_file, encoding='utf-8-sig')
    df['date'] = pd.to_datetime(dict(year=df['year'], month=df['month'], day=1))
    monthly = df.groupby(['category', 'date'], as_index=False).agg(
        actual=('quantity', 'sum'), is_rutab=('is_rutab', 'max'),
        is_imputed=('is_imputed', 'max'))
    labels = models.resolve_categories(monthly['category'].unique())
    one, rolling, summary, horizons = [], [], [], []
    for name, info in models.SELECTED.items():
        label, model = labels[name], info['model']
        series = monthly[monthly['category'] == label].set_index('date').sort_index().asfreq('MS')
        n = len(series)
        split = int(round(n * .8))
        print(f'{name}: {model}; {split} training / {n-split} testing months')
        category_one, category_rolling = [], []
        for i in range(split, n):
            history = series.iloc[:i]
            date = series.index[i]
            try:
                prior_date = date - pd.DateOffset(years=1)
                pred, raw = predict(model, history, [int(history.loc[prior_date, 'is_rutab'])])
                category_one.append(dict(category=label, category_en=name, model=model,
                    date=date, actual=series['actual'].iloc[i], predicted=pred[0],
                    raw_prediction=raw[0], is_imputed=int(series['is_imputed'].iloc[i])))
                dates = series.index[i:min(i+3,n)]
                flags = [int(history.loc[d-pd.DateOffset(years=1), 'is_rutab']) for d in dates]
                preds, raws = predict(model, history, flags)
                for h, (d, p, r) in enumerate(zip(dates, preds, raws), 1):
                    category_rolling.append(dict(category=label, category_en=name, model=model,
                        origin=history.index[-1], date=d, horizon_months=h,
                        actual=series.loc[d,'actual'], predicted=p, raw_prediction=r,
                        is_imputed=int(series.loc[d,'is_imputed']), error=series.loc[d,'actual']-p))
            except Exception:
                logging.exception('Evaluation failed for %s at %s', name, date)
                raise
        a, b = pd.DataFrame(category_one), pd.DataFrame(category_rolling)
        summary.append(dict(category=label, category_en=name, model=model,
                            training_months=split, test_months=n-split, **metrics(a)))
        for h, group in b.groupby('horizon_months'):
            m = metrics(group)
            horizons.append(dict(category=label, model=model, horizon_months=h,
                                 n_observations=m['n_observations'], RMSE_tons=m['RMSE']))
        one.extend(category_one)
        rolling.extend(category_rolling)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    results = pd.DataFrame(summary)
    for filename, frame in [
        ('dataset3_forecast_predictions.csv', pd.DataFrame(one)),
        ('dataset3_forecast_metrics.csv', results),
        ('dataset3_rolling_origin_predictions.csv', pd.DataFrame(rolling)),
        ('dataset3_rolling_origin_horizon_metrics.csv', pd.DataFrame(horizons))]:
        frame.to_csv(output_dir / filename, index=False, encoding='utf-8-sig')
    print(results.to_string(index=False))
    print('Application evaluation saved to:', output_dir)
    return results, pd.DataFrame(horizons)


if __name__ == '__main__':
    evaluate()
