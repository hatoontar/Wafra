from django.urls import path

from . import farmer_views

# No trailing slashes. Mounted under /api/farmer/ in wafra_backend/urls.py.
urlpatterns = [
    path('profile', farmer_views.farmer_profile, name='farmer-profile'),
    path('produce', farmer_views.farmer_produce, name='farmer-produce'),
    path('stats', farmer_views.farmer_stats, name='farmer-stats'),
    path('requests', farmer_views.farmer_requests, name='farmer-requests'),
    path('agreements', farmer_views.farmer_agreements, name='farmer-agreements'),
    path('notifications', farmer_views.farmer_notifications, name='farmer-notifications'),
]
