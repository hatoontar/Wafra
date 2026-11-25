"""Farmer profile and crops: /api/farmer/profile and /api/farmer/produce.

Based on the first version written for the crops and account screens, with:
- the farmer taken from the login token (never from ?email=), so a farmer can only
  read and change their own data;
- the same errors as the rest of the API: {"error": {"code", "message"}};
- no trailing slashes (see farmer_urls.py);
- the same field names as before (farm_name, phone_num, produce_id, ...), because
  the app already uses them.
"""
import math
import uuid

from django.db import IntegrityError, transaction
from django.db.models import Avg
from django.http import JsonResponse
from forecasting.forecast_links import link_produce_to_forecasts

from forecasting.location_validation import (
    LOCATION_INVALID,
    LOCATION_UNAVAILABLE,
    check_location,
)
from forecasting.models import Buyer, Farmer, For, OrderRequest, Produce, Rating, Views
from forecasting.weather_responses import LOCATIONS_UNAVAILABLE

from .validators import is_valid_saudi_phone, normalize_phone, phone_variants
from .views import ApiError, account_from_request, endpoint, invalid_data, read_json

FARMER_RATE_LIMIT = 200  # requests per IP per 15 minutes, own counter ('farmer' scope)

FARMERS_ONLY = (403, 'FARMERS_ONLY', 'هذه الخدمة متاحة للمزارعين فقط.')

# Same lists as the model, so the endpoints and the database cannot disagree.
CATEGORIES = tuple(value for value, _ in Produce._meta.get_field('category').choices)
AVAILABILITY = tuple(value for value, _ in Produce._meta.get_field('availability').choices)
VISIBILITY = tuple(value for value, _ in Farmer._meta.get_field('visibility').choices)

# Profile fields the farmer may change, with the longest value each column allows.
EDITABLE_PROFILE_FIELDS = {
    'name': 50,
    'farm_name': 100,
    'phone_num': 20,
    'city': 50,
    'region': 50,
    'address': 50,
    'agricultural_reg_no': 20,
    'visibility': 20,
}


# ---------- helpers ----------

def current_farmer(request):
    """The logged-in farmer. 401 comes from account_from_request, 403 for buyers."""
    role, account = account_from_request(request)
    if role != 'farmer':
        raise ApiError(*FARMERS_ONLY)
    return account


def text_value(body, key, max_len):
    value = body.get(key)
    value = value.strip() if isinstance(value, str) else ''
    if not value or len(value) > max_len:
        raise invalid_data()
    return value


def number_value(body, key, kind):
    """A number that is not negative. kind is float or int."""
    value = body.get(key)
    if isinstance(value, bool):
        raise invalid_data()
    try:
        if kind is int and isinstance(value, float) and not value.is_integer():
            raise ValueError
        number = kind(value)
    except (TypeError, ValueError):
        raise invalid_data()
    if (kind is float and not math.isfinite(number)) or number < 0:
        raise invalid_data()
    return number


def choice_value(body, key, allowed):
    value = body.get(key)
    if value not in allowed:
        raise invalid_data()
    return value


def duplicate_error():
    return ApiError(409, 'DUPLICATE_DATA', 'رقم الجوال أو رقم التسجيل مستخدم مسبقًا')


def produce_not_found():
    return ApiError(404, 'PRODUCE_NOT_FOUND', 'المحصول غير موجود')


def profile_json(farmer):
    return {
        'name': farmer.name,
        'farm_name': farmer.farm_name,
        'email': farmer.email,
        'phone_num': farmer.phone_num,
        'city': farmer.city,
        'region': farmer.region,
        'address': farmer.address,
        'agricultural_reg_no': farmer.agricultural_reg_no,
        'visibility': farmer.visibility,
        'rating': float(farmer.rating) if farmer.rating is not None else None,
    }


# ---------- /api/farmer/profile ----------

@endpoint(('GET', 'PATCH', 'DELETE'), scope='farmer', limit=FARMER_RATE_LIMIT)
def farmer_profile(request):
    farmer = current_farmer(request)

    if request.method == 'DELETE':
        return delete_account(farmer)
    if request.method == 'PATCH':
        return update_profile(request, farmer)
    return JsonResponse(profile_json(farmer))


def update_profile(request, farmer):
    body = read_json(request)

    updates = {}
    for field, max_len in EDITABLE_PROFILE_FIELDS.items():
        if field in body:
            updates[field] = text_value(body, field, max_len)
    if not updates:
        raise invalid_data()

    if 'visibility' in updates and updates['visibility'] not in VISIBILITY:
        raise invalid_data()

    if 'phone_num' in updates:
        if not is_valid_saudi_phone(updates['phone_num']):
            raise invalid_data()
        updates['phone_num'] = normalize_phone(updates['phone_num'])
        variants = phone_variants(updates['phone_num'])
        if (
            Farmer.objects.filter(phone_num__in=variants).exclude(pk=farmer.pk).exists()
            or Buyer.objects.filter(phone_num__in=variants).exists()
        ):
            raise duplicate_error()

    if 'agricultural_reg_no' in updates:
        taken = Farmer.objects.filter(
            agricultural_reg_no=updates['agricultural_reg_no']
        ).exclude(pk=farmer.pk)
        if taken.exists():
            raise duplicate_error()

    # A new city or region must be a pair from GET /api/weather/locations.
    if 'city' in updates or 'region' in updates:
        result = check_location(
            region=updates.get('region', farmer.region),
            city=updates.get('city', farmer.city),
        )
        if result == LOCATION_UNAVAILABLE:
            raise ApiError(*LOCATIONS_UNAVAILABLE)
        if result == LOCATION_INVALID:
            raise ApiError(400, 'VALIDATION', 'المدينة غير مدرجة ضمن المنطقة المختارة')

    for field, value in updates.items():
        setattr(farmer, field, value)
    try:
        farmer.save(update_fields=list(updates))
    except IntegrityError:
        raise duplicate_error()

    return JsonResponse({'message': 'تم تحديث الملف الشخصي', **profile_json(farmer)})


def delete_account(farmer):
    """Deletes the account with its crops and forecast links."""
    with transaction.atomic():
        produce_ids = list(
            Produce.objects.filter(farmer_email=farmer.email).values_list('produce_id', flat=True)
        )
        Views.objects.filter(farmer_email=farmer.email).delete()
        For.objects.filter(produce_id__in=produce_ids).delete()
        Produce.objects.filter(farmer_email=farmer.email).delete()
        farmer.delete()
    return JsonResponse({'message': 'تم حذف الحساب'})


# ---------- /api/farmer/produce ----------

@endpoint(('GET', 'POST', 'PATCH', 'DELETE'), scope='farmer', limit=FARMER_RATE_LIMIT)
def farmer_produce(request):
    farmer = current_farmer(request)

    if request.method == 'POST':
        return add_produce(request, farmer)
    if request.method == 'PATCH':
        return update_produce(request, farmer)
    if request.method == 'DELETE':
        return delete_produce(request, farmer)
    return list_produce(farmer)


def list_produce(farmer):
    produces = Produce.objects.filter(farmer_email=farmer.email).order_by('produce_id')
    return JsonResponse({
        'produces': [
            {
                'produce_id': item.produce_id,
                'produce_name': item.produce_name,
                'price': item.price,
                'quantity': item.quantity,
                'availability': item.availability,
                'category': item.category,
            }
            for item in produces
        ]
    })


def add_produce(request, farmer):
    body = read_json(request)

    with transaction.atomic():
    
     produce = Produce.objects.create(
        produce_id='P' + uuid.uuid4().hex[:9],
        produce_name=text_value(body, 'produce_name', 100),
        price=number_value(body, 'price', float),
        quantity=number_value(body, 'quantity', int),
        availability=choice_value(body, 'availability', AVAILABILITY),
        category=choice_value(body, 'category', CATEGORIES),
        farmer_email=farmer.email,
        recommendation_id='',
    )

    link_produce_to_forecasts(produce)
    return JsonResponse(
        {'message': 'تمت إضافة المحصول', 'produce_id': produce.produce_id}, status=201
    )


def own_produce(farmer, produce_id):
    if not isinstance(produce_id, str) or not produce_id:
        raise invalid_data()
    produce = Produce.objects.filter(produce_id=produce_id, farmer_email=farmer.email).first()
    if produce is None:
        raise produce_not_found()
    return produce


def update_produce(request, farmer):
    body = read_json(request)
    produce = own_produce(farmer, body.get('produce_id'))

    changed = []
    if 'price' in body:
        produce.price = number_value(body, 'price', float)
        changed.append('price')
    if 'quantity' in body:
        produce.quantity = number_value(body, 'quantity', int)
        changed.append('quantity')
    if 'availability' in body:
        produce.availability = choice_value(body, 'availability', AVAILABILITY)
        changed.append('availability')
    if not changed:
        raise invalid_data()

    produce.save(update_fields=changed)
    return JsonResponse({'message': 'تم تحديث المحصول', 'produce_id': produce.produce_id})


def delete_produce(request, farmer):
    produce = own_produce(farmer, request.GET.get('produce_id'))
    with transaction.atomic():
        For.objects.filter(produce_id=produce.produce_id).delete()
        produce.delete()
    return JsonResponse({'message': 'تم حذف المحصول', 'produce_id': produce.produce_id})


# ---------- /api/farmer/stats ----------

@endpoint('GET', scope='farmer', limit=FARMER_RATE_LIMIT)
def farmer_stats(request):
    """The three numbers on the home screen: rating, crops and requests."""
    farmer = current_farmer(request)

    ratings = Rating.objects.filter(farmer_email=farmer.email)
    average = ratings.aggregate(average=Avg('score'))['average']

    return JsonResponse({
        # None until at least one buyer has rated this farmer.
        'average_rating': round(float(average), 1) if average is not None else None,
        'rating_count': ratings.count(),
        'produce_count': Produce.objects.filter(farmer_email=farmer.email).count(),
        # Every request a buyer sent to this farmer (pending, accepted and rejected).
        'request_count': OrderRequest.objects.filter(farmer_email=farmer.email).count(),
    })
