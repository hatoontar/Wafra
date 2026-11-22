from django.urls import path

from . import views

# No trailing slashes: the app calls /api/auth/login, /api/auth/register, ...
urlpatterns = [
    path('register', views.register, name='auth-register'),
    path('login', views.login, name='auth-login'),
    path('me', views.me, name='auth-me'),
    path('me/location', views.update_location, name='auth-me-location'),
    path('forgot-password', views.forgot_password, name='auth-forgot-password'),
    path('verify-otp', views.verify_otp, name='auth-verify-otp'),
    path('reset-password', views.reset_password, name='auth-reset-password'),
]
