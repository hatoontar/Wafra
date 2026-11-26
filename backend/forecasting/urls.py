from django.urls import path

from . import weather_views
from . import forecast_views
from . import crop_views
from . import harvest_views

# No trailing slashes, like accounts.urls. Mounted under /api/ in wafra_backend/urls.py.
urlpatterns = [
    path("weather", weather_views.weather_view, name="weather"),
    path("weather/locations", weather_views.locations_view, name="weather-locations"),
    path("forecasting/my-crops", forecast_views.my_crop_forecasts, name="my-crop-forecasts"),
    path("forecasting/market-crops", forecast_views.market_crop_forecasts, name="market-crop-forecasts"),
    path("forecasting/categories", forecast_views.category_forecasts, name="category-forecasts"),
    path("forecasting/harvest-recommendation", harvest_views.harvest_recommendation, name="harvest-recommendation"),
    path("crops", crop_views.crop_options, name="crop-options"),
]