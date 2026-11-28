from django.urls import path

from . import views, weather_views
from . import forecast_views
from . import crop_views
from . import harvest_views

urlpatterns = [
    path('agreement-template/', views.agreement_template_latest, name='agreement-template-latest'),
    path('produce/', views.produce_list, name='produce-list'),
    path('farms/', views.farms_list, name='farms-list'),
    path('farms/<str:farmer_email>/produce/', views.farm_produce, name='farm-produce'),
    path('orders/', views.orders_collection, name='orders-collection'),
    path('orders/<str:request_id>/', views.order_detail, name='order-detail'),
    path('agreements/', views.agreements_create, name='agreements-create'),
    path('ratings/', views.ratings_create, name='ratings-create'),
    path('buyers/me/', views.buyer_detail, name='buyer-detail'),
    path('notifications/', views.notifications_collection, name='notifications-collection'),
    path('crops/', views.crops_list, name='crops-list'),
    path('crop-care/', views.crop_care_create, name='crop-care-create'),
    path('datasets/upload/', views.dataset_upload, name='dataset-upload'),
    # No trailing slashes, like accounts.urls.
    path("weather", weather_views.weather_view, name="weather"),
    path("weather/locations", weather_views.locations_view, name="weather-locations"),
    path("forecasting/my-crops", forecast_views.my_crop_forecasts, name="my-crop-forecasts"),
    path("forecasting/market-crops", forecast_views.market_crop_forecasts, name="market-crop-forecasts"),
    path("forecasting/categories", forecast_views.category_forecasts, name="category-forecasts"),
    path("forecasting/harvest-recommendation", harvest_views.harvest_recommendation, name="harvest-recommendation"),
    path("crops", crop_views.crop_options, name="crop-options"),
]
