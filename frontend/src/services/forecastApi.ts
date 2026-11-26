// src/services/forecastApi.ts
//
// Yearly crop demand forecasts (Bearer token, farmers only):
//   GET /api/forecasting/my-crops      the farmer's own crops
//   GET /api/forecasting/market-crops  the crops with the highest demand in the market
// Both return up to four crops, ranked by predicted demand. The years come from the
// server (never hardcoded) and the unit is the number of expected requests.

import { apiRequest } from './api';

export type CropForecast = {
  forecast_id: string;
  crop_name: string;
  forecast_year: number;
  predicted_requests: number;
  lower_bound: number;
  upper_bound: number;
  confidence_level: number;
  unit: string;
};

export type CropForecastResponse = {
  forecast_year: number | null; // null when no forecast is stored yet
  historical_cutoff_year: number | null;
  unit: string;
  forecasts: CropForecast[]; // 0 to 4 items, highest demand first
};

export async function getMyCropForecasts() {
  return apiRequest<CropForecastResponse>('/forecasting/my-crops');
}

export async function getMarketCropForecasts() {
  return apiRequest<CropForecastResponse>('/forecasting/market-crops');
}

// ---- category demand: GET /api/forecasting/categories?category=...&months=1|2|3 ----

export type ForecastCategory = 'Vegetables' | 'Fruits' | 'Dates' | 'Feed';

export type CategoryForecastPoint = {
  forecast_id: string;
  forecast_month: string; // "YYYY-MM"
  expected_demand_tons: number;
  lower_bound: number;
  upper_bound: number;
  confidence_level: number;
  prediction_horizon: number;
  unit: string; // "tons"
};

export type CategoryForecastResponse = {
  category: ForecastCategory;
  historical_cutoff: string; // "YYYY-MM"
  forecast_duration_months: number;
  unit: string; // "tons"
  forecasts: CategoryForecastPoint[]; // one per month, oldest first
  demand_level: 'Low' | 'Medium' | 'High';
  demand_level_ar: string; // منخفض / متوسط / مرتفع
  average_price: number | null; // null for Feed, or when no crop is listed as ready
  price_unit: string; // "ريال / كجم"
};

export async function getCategoryForecast(category: ForecastCategory, months: number) {
  return apiRequest<CategoryForecastResponse>(
    `/forecasting/categories?category=${encodeURIComponent(category)}&months=${months}`
  );
}
