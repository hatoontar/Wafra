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
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Avg
from django.http import JsonResponse
from django.utils import timezone
from forecasting.forecast_links import link_produce_to_forecasts
from forecasting.harvest_recommendations import recommendation_id_for_produce_category

from forecasting.location_validation import (
    LOCATION_INVALID,
    LOCATION_UNAVAILABLE,
    check_location,
)
from forecasting.models import (
    AgreementTemplate,
    Buyer,
    Farmer,
    For,
    OrderRequest,
    Produce,
    Rating,
    SalesAgreement,
    Views,
)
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
        if field not in body:
            continue
        if field == 'address':
            # The address is optional at sign-up, so it may be empty.
            value = body.get(field)
            if not isinstance(value, str) or len(value.strip()) > max_len:
                raise invalid_data()
            updates[field] = value.strip()
        else:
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
        # The number can be added once; after that it can no longer be changed.
        current = (farmer.agricultural_reg_no or '').strip()
        if current and updates['agricultural_reg_no'] != current:
            raise ApiError(
                403,
                'REGISTRATION_NUMBER_LOCKED',
                'لا يمكن تعديل رقم التسجيل الزراعي بعد إضافته',
            )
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


def require_registration_number(farmer, availability):
    """A crop can only be offered for sale (Ready) by a farmer who has an agricultural number."""
    if availability == 'Ready' and not (farmer.agricultural_reg_no or '').strip():
        raise ApiError(
            403,
            'REGISTRATION_NUMBER_REQUIRED',
            'لا يمكن عرض المحصول للبيع بدون رقم تسجيل زراعي، أضف الرقم من حسابك أولًا',
        )


def add_produce(request, farmer):
    body = read_json(request)
    category = choice_value(body, 'category', CATEGORIES)
    produce_name = text_value(body, 'produce_name', 100)
    price = number_value(body, 'price', float)
    quantity = number_value(body, 'quantity', int)
    availability = choice_value(body, 'availability', AVAILABILITY)
    require_registration_number(farmer, availability)

    with transaction.atomic():
        # A farmer lists each crop once; change its price or quantity with Edit instead.
        if Produce.objects.filter(farmer_email=farmer.email, produce_name=produce_name).exists():
            raise ApiError(409, 'DUPLICATE_PRODUCE', 'هذا المحصول مضاف مسبقًا')

        produce = Produce.objects.create(
            produce_id='P' + uuid.uuid4().hex[:9],
            produce_name=produce_name,
            price=price,
            quantity=quantity,
            availability=availability,
            category=category,
            farmer_email=farmer.email,
            recommendation_id=recommendation_id_for_produce_category(category),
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
        require_registration_number(farmer, produce.availability)
        changed.append('availability')
    if not changed:
        raise invalid_data()

    produce.save(update_fields=changed)
    return JsonResponse({'message': 'تم تحديث المحصول', 'produce_id': produce.produce_id})


def delete_produce(request, farmer):
    produce = own_produce(farmer, request.GET.get('produce_id'))
    with transaction.atomic():
        # A crop with a buyer request still waiting cannot be deleted: the request would
        # lose its crop name. The farmer accepts or rejects those requests first.
        if OrderRequest.objects.filter(produce_id=produce.produce_id, status='Pending').exists():
            raise ApiError(
                409,
                'PRODUCE_HAS_PENDING_REQUESTS',
                'لا يمكن حذف المحصول لوجود طلبات قيد الانتظار عليه، اقبلها أو ارفضها أولًا',
            )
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


# ---------- /api/farmer/notifications ----------

NOTIFICATION_DAYS = 7    # how far back the list goes
NOTIFICATION_LIMIT = 50  # most cards returned at once


@endpoint('GET', scope='farmer', limit=FARMER_RATE_LIMIT)
def farmer_notifications(request):
    """New buy requests for the logged-in farmer, newest first.

    There is no Notification table: every card is built from an OrderRequest,
    with the buyer's name and the crop's name looked up next to it. Whether a
    card was read is remembered on the farmer's phone, not here.
    """
    farmer = current_farmer(request)
    since = timezone.now() - timedelta(days=NOTIFICATION_DAYS)

    orders = list(
        OrderRequest.objects.filter(farmer_email=farmer.email, date_created__gte=since)
        .order_by('-date_created', '-request_id')[:NOTIFICATION_LIMIT]
    )

    buyers = dict(
        Buyer.objects.filter(email__in={o.buyer_email for o in orders})
        .values_list('email', 'organization_name')
    )
    crops = dict(
        Produce.objects.filter(produce_id__in={o.produce_id for o in orders})
        .values_list('produce_id', 'produce_name')
    )

    return JsonResponse({
        'notifications': [
            {
                'id': order.request_id,
                'type': 'new_request',
                'request_id': order.request_id,
                'buyer_name': buyers.get(order.buyer_email, 'مشتري'),
                'produce_name': crops.get(order.produce_id, 'محصول'),
                'quantity': order.quantity,
                'status': order.status,
                'created_at': order.date_created.isoformat(),
            }
            for order in orders
        ],
    })


# ---------- /api/farmer/requests ----------

REQUEST_LIMIT = 200  # most requests returned at once
DECISIONS = ('Accepted', 'Rejected')


def request_not_found():
    return ApiError(404, 'REQUEST_NOT_FOUND', 'الطلب غير موجود')


@endpoint(('GET', 'PATCH'), scope='farmer', limit=FARMER_RATE_LIMIT)
def farmer_requests(request):
    """The buy requests sent to the logged-in farmer (GET) and accepting or rejecting one (PATCH)."""
    farmer = current_farmer(request)
    if request.method == 'PATCH':
        return decide_request(request, farmer)
    return list_requests(farmer)


def list_requests(farmer):
    orders = list(
        OrderRequest.objects.filter(farmer_email=farmer.email)
        .order_by('-date_created', '-request_id')[:REQUEST_LIMIT]
    )
    buyers = {
        buyer.email: buyer
        for buyer in Buyer.objects.filter(email__in={o.buyer_email for o in orders})
    }
    crops = dict(
        Produce.objects.filter(produce_id__in={o.produce_id for o in orders})
        .values_list('produce_id', 'produce_name')
    )
    with_agreement = set(
        SalesAgreement.objects.filter(request_id__in=[o.request_id for o in orders])
        .values_list('request_id', flat=True)
    )
    return JsonResponse({
        'requests': [
            {
                'request_id': order.request_id,
                'buyer_name': buyers[order.buyer_email].organization_name if order.buyer_email in buyers else 'مشتري',
                'buyer_phone': buyers[order.buyer_email].phone_num if order.buyer_email in buyers else '',
                'buyer_email': order.buyer_email,
                'buyer_reg_no': (buyers[order.buyer_email].commercial_reg_no or '') if order.buyer_email in buyers else '',
                'produce_name': crops.get(order.produce_id, 'محصول'),
                'quantity': order.quantity,
                'total_price': float(order.total_price),
                'status': order.status,
                'has_agreement': order.request_id in with_agreement,
            }
            for order in orders
        ],
    })


def decide_request(request, farmer):
    body = read_json(request)
    request_id = body.get('request_id')
    decision = body.get('status')
    if not isinstance(request_id, str) or decision not in DECISIONS:
        raise invalid_data()

    with transaction.atomic():
        order = (
            OrderRequest.objects.select_for_update()
            .filter(request_id=request_id, farmer_email=farmer.email)
            .first()
        )
        if order is None:
            raise request_not_found()
        if order.status != 'Pending':
            raise ApiError(409, 'REQUEST_ALREADY_DECIDED', 'تم اتخاذ قرار بشأن هذا الطلب مسبقًا')
        if decision == 'Accepted':
            # The crop's stock goes down by the accepted quantity. Other orders accepted since
            # this one was placed may have used it up, so it is checked again here.
            produce = (
                Produce.objects.select_for_update()
                .filter(produce_id=order.produce_id, farmer_email=farmer.email)
                .first()
            )
            if produce is not None:
                if order.quantity > produce.quantity:
                    raise ApiError(
                        409,
                        'QUANTITY_EXCEEDS_STOCK',
                        f'الكمية المتاحة حاليًا {produce.quantity} كجم فقط، لا يمكن قبول هذا الطلب',
                    )
                produce.quantity -= order.quantity
                produce.save(update_fields=['quantity'])
        order.status = decision
        order.save(update_fields=['status'])

    return JsonResponse({'message': 'تم تحديث الطلب', 'request_id': order.request_id, 'status': order.status})


@endpoint('POST', scope='farmer', limit=FARMER_RATE_LIMIT)
def farmer_agreements(request):
    """POST /api/farmer/agreements — the farmer creates the agreement (التعهد) for a request
    they accepted. This is what the buyer is told about, and what "عرض التعهد" shows.
    Sending it again does nothing new (one agreement per request)."""
    farmer = current_farmer(request)
    body = read_json(request)
    request_id = body.get('request_id')
    if not isinstance(request_id, str) or not request_id:
        raise invalid_data()

    order = OrderRequest.objects.filter(request_id=request_id, farmer_email=farmer.email).first()
    if order is None:
        raise request_not_found()
    if order.status != 'Accepted':
        raise ApiError(409, 'REQUEST_NOT_ACCEPTED', 'يمكن إنشاء التعهد بعد قبول الطلب فقط')

    template = AgreementTemplate.objects.order_by('-agreement_template_id').first()
    agreement, created = SalesAgreement.objects.get_or_create(
        request_id=order.request_id,
        defaults={
            'buyer_email': order.buyer_email,
            'farmer_email': order.farmer_email,
            'agreement_template_id': template.agreement_template_id if template else '',
        },
    )
    return JsonResponse(
        {
            'message': 'تم إنشاء التعهد',
            'request_id': order.request_id,
            'created': created,
            'date': agreement.date.isoformat(),
        },
        status=201 if created else 200,
    )
