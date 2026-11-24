from django.urls import path

from . import weather_views
from . import crop_views

# No trailing slashes, like accounts.urls. Mounted under /api/ in wafra_backend/urls.py.
urlpatterns = [
    path("weather", weather_views.weather_view, name="weather"),
    path("weather/locations", weather_views.locations_view, name="weather-locations"),
    path("crops", crop_views.crop_options, name="crop-options"),
]