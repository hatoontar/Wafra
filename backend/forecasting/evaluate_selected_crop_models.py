"""Application evaluation: fixed crop models and separate Naive review."""
from pathlib import Path
import numpy as np
import pandas as pd

if __package__:
    from . import forecast_models_crop_requests as models
else:
    import forecast_models_crop_requests as models

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'data'
OUTPUT_DIR = HERE / 'application_evaluation_dataset2'
SELECTION_FILE = HERE / 'model_comparison_dataset2_grouped' / 'selected_model_by_crop.csv'


def evaluate(input_file=DATA / 'crop_requests_grouped.csv',
             selection_file=SELECTION_FILE,
             audit_file=DATA / 'crop_requests_missing_audit.csv',
             new_crops_file=DATA / 'crop_requests_new_crops.csv',
             output_dir=OUTPUT_DIR):
    df = pd.read_csv(input_file, encoding='utf-8-sig')
    selection = pd.read_csv(selection_file, encoding='utf-8-sig')
    audit = pd.read_csv(audit_file, encoding='utf-8-sig')
    extras = pd.read_csv(new_crops_file, encoding='utf-8-sig')
    models.validate_input(df)
    if selection['Crop'].duplicated().any() or set(selection['Crop']) != set(df['crop']):
        raise ValueError('Selected-model mapping must match the supported crop groups.')
    if not selection['Selected model'].isin(models.MODELS).all():
        raise ValueError('Invalid selected model.')
    if not np.isfinite(df['requests']).all() or (df['requests'] < 0).any():
        raise ValueError('Invalid cleaned request counts.')
    # A grouped leafy observation is imputed if any component was imputed.
    supported_names = set(df['crop'])
    imputed = {(models.LEAFY_NAME if c in models.ORIGINAL_LEAFY_NAMES else c, int(y))
               for c, y in zip(audit['crop'], audit['missing_year'])
               if c in supported_names or c in models.ORIGINAL_LEAFY_NAMES}
    predictions, metrics, review, extra_predictions = [], [], [], []
    clipping, failures = [], []

    def evaluate_series(crop, series, model, missing_years):
        rows = models.expanding_window_validation(crop, series, model, clipping, failures)
        for row in rows:
            row['is_imputed'] = row['year'] in missing_years
            row['used_in_metrics'] = (not row['is_imputed'] and row['status'] == 'forecast'
                                      and np.isfinite(row['prediction']))
            if row['is_imputed']:
                row['abs_error'] = np.nan
        valid = [r for r in rows if r['used_in_metrics']]
        scores = (models.calculate_metrics([r['actual'] for r in valid],
                                           [r['prediction'] for r in valid])
                  if valid else {'MAE': np.nan, 'RMSE': np.nan, 'WAPE': np.nan})
        return rows, {'Crop': crop, 'Selected model': model,
                      'Test forecasts used': len(valid), **scores}

    for crop, model in zip(selection['Crop'], selection['Selected model']):
        series = df[df['crop'] == crop].sort_values('year').set_index('year')['requests']
        rows, scores = evaluate_series(crop, series, model,
                                      {y for c, y in imputed if c == crop})
        predictions.extend(rows)
        metrics.append(scores)

    for crop, group in extras.groupby('crop'):
        group = group.sort_values('year')
        genuine = int(group['genuine_observations'].iloc[0])
        missing = float(group['missing_percentage'].iloc[0])
        flags = group['is_imputed'].astype(str).str.lower().isin(['true', '1'])
        series = group.set_index('year')['requests']
        scores = {'Test forecasts used': 0, 'MAE': np.nan, 'RMSE': np.nan, 'WAPE': np.nan}
        if genuine >= 5 and series.notna().all():
            rows, scores = evaluate_series(crop, series, 'Naive', set(group.loc[flags, 'year']))
            extra_predictions.extend(rows)
        eligible = scores['Test forecasts used'] > 0
        review.append({'crop': crop, 'model': 'Naive', 'genuine_observations': genuine,
                       'missing_percentage': missing, 'eligible': eligible,
                       'status': 'Manual review required' if eligible else 'Insufficient historical data',
                       **{k: scores[k] for k in ['Test forecasts used', 'MAE', 'RMSE', 'WAPE']}})

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    metric_df = pd.DataFrame(metrics)
    review_df = pd.DataFrame(review, columns=['crop','model','genuine_observations','missing_percentage','eligible','status','Test forecasts used','MAE','RMSE','WAPE'])
    prediction_df = pd.DataFrame(predictions)
    outputs = {
        'selected_model_predictions.csv': prediction_df,
        'selected_model_metrics.csv': metric_df,
        'selected_model_rmse_by_crop.csv': metric_df[['Crop','Selected model','Test forecasts used','RMSE']],
        'new_crop_evaluation_review.csv': review_df,
        'new_crop_predictions.csv': pd.DataFrame(extra_predictions, columns=prediction_df.columns),
        'negative_forecasts_clipped_to_zero.csv': pd.DataFrame(clipping, columns=['crop','forecast_year','validation_year','model','stage','arima_order','original_prediction','corrected_prediction']),
        'model_failures_and_naive_fallbacks.csv': pd.DataFrame(failures, columns=['crop','year','model','failure_reason','fallback','fallback_prediction']),
    }
    for name, frame in outputs.items():
        frame.to_csv(output_dir / name, index=False, encoding='utf-8-sig')
    print(metric_df.to_string(index=False))
    print(f'Supported groups evaluated: {len(metric_df)}')
    print(f'Additional labels reviewed: {len(review_df)}')
    print(f'Eligible additional labels: {int(review_df["eligible"].sum())}')
    if metric_df['RMSE'].isna().any():
        print('WARNING: Some supported groups have no evaluable RMSE; review before forecasting.')
    return metric_df, review_df


if __name__ == '__main__':
    evaluate()
