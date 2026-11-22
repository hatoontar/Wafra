from django.apps import AppConfig


class ForecastingConfig(AppConfig):
    name = 'forecasting'

    def ready(self):
        # Load the static cities reference CSV once at startup.
        # load_cities() never raises: on failure it logs an error and the
        # weather lookup retries once when the data is first needed.
        from . import weather
        weather.load_cities()
