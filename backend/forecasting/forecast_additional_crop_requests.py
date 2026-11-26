"""Generate annual Naive forecasts for additional crop labels, for review only."""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'data'
EVALUATION_DIR = HERE / 'application_evaluation_dataset2'


def main(input_file=DATA / 'crop_requests_new_crops.csv',
         review_file=EVALUATION_DIR / 'new_crop_evaluation_review.csv',
         supported_file=DATA / 'crop_requests_grouped.csv',
         output_file=None):
    extras = pd.read_csv(input_file, encoding='utf-8-sig')
    review = pd.read_csv(review_file, encoding='utf-8-sig')
    supported = pd.read_csv(supported_file, encoding='utf-8-sig')
    cutoff = int(supported['year'].max())
    forecast_year = cutoff + 1
    if review['crop'].duplicated().any() or set(review['crop']) != set(extras['crop']):
        raise ValueError('Additional crop history and evaluation review do not match.')
    if set(review['crop']) & set(supported['crop']):
        raise ValueError('Additional crop review contains a supported group.')
    groups = dict(tuple(extras.groupby('crop')))
    rows = []
    for record in review.to_dict('records'):
        crop = record['crop']
        eligible = str(record['eligible']).lower() in ('true', '1')
        row = {**record, 'ForecastYear': forecast_year,
               'TrainingEndYear': np.nan, 'PredictedRequests': np.nan,
               'LowerBoundRequests': np.nan, 'UpperBoundRequests': np.nan,
               'ConfidenceLevel': np.nan, 'PredictionHorizon': np.nan,
               'ReviewRequired': True}
        if eligible:
            history = groups[crop].sort_values('year')
            years = history['year'].tolist()
            values = history['requests'].to_numpy(dtype=float)
            rmse = float(record['RMSE'])
            if (years != list(range(int(years[0]), cutoff + 1))
                    or not np.isfinite(values).all() or (values < 0).any()
                    or not np.isfinite(rmse) or rmse < 0
                    or int(record['genuine_observations']) < 5
                    or int(record['Test forecasts used']) < 1):
                raise ValueError(f'Inconsistent eligible review data for {crop!r}.')
            prediction = float(values[-1])
            row.update(TrainingEndYear=cutoff, PredictedRequests=prediction,
                       LowerBoundRequests=max(0.0, prediction - 1.28 * rmse),
                       UpperBoundRequests=prediction + 1.28 * rmse,
                       ConfidenceLevel=0.80, PredictionHorizon=365)
        rows.append(row)
    columns = list(review.columns) + ['ForecastYear', 'TrainingEndYear',
        'PredictedRequests', 'LowerBoundRequests', 'UpperBoundRequests',
        'ConfidenceLevel', 'PredictionHorizon', 'ReviewRequired']
    result = pd.DataFrame(rows, columns=columns)
    path = Path(output_file) if output_file is not None else (
        HERE / f'future_crop_requests_{forecast_year}' / 'additional_crop_forecasts_review.csv')
    path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(path, index=False, encoding='utf-8-sig')
    count = int(result['PredictedRequests'].notna().sum())
    print(f'Forecast year: {forecast_year}')
    print(f'Additional labels reviewed: {len(result)}')
    print(f'Naive forecasts generated: {count}')
    print(f'Insufficient historical data: {len(result) - count}')
    print(f'Review CSV saved: {path}')
    return result


if __name__ == '__main__':
    main()
