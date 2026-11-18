
from django.urls import path
from . import views

urlpatterns = [
    path('farmer/profile/', views.farmer_profile, name='farmer-profile'),
    path('farmer/produce/', views.farmer_produce, name='farmer-produce'),
]
