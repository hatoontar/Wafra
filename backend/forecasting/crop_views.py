from django.http import JsonResponse

from accounts.views import endpoint
from .crop_catalog import PRODUCE_OPTIONS


@endpoint("GET", scope="forecasting")
def crop_options(request):
    return JsonResponse({
        "crops": PRODUCE_OPTIONS,
    })