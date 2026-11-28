import csv
import io
import json
import re
import uuid
from datetime import datetime, timedelta, timezone

from dateutil import parser as date_parser

from django.db import DatabaseError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from accounts.views import ApiError, account_from_request

from .models import (
    AgreementTemplate,
    Buyer,
    CropCare,
    DataRecord,
    DataSet,
    Farmer,
    OrderRequest,
    Produce,
    Rating,
    SalesAgreement,
)

# DataSet.admin_email is only CharField(max_length=10) in the schema — too
# short for a real email, but that's the existing column, not something this
# batch of endpoints changes. Truncated on write so inserts don't 500.
DATASET_ADMIN_EMAIL_MAX_LEN = 10

TIME_COLUMN_KEYWORDS = ['وقت', 'تاريخ', 'date', 'time']
DEMAND_COLUMN_KEYWORDS = ['طلب', 'كمية', 'quantity', 'demand', 'request']

# Produce/OrderRequest have no "unit" column in the database yet — every
# item in this app is sold by weight, so this is the one default used
# everywhere until a real unit field is added.
DEFAULT_UNIT = 'كجم'

CATEGORY_LABELS = {
    'Fruits': 'فواكه',
    'Vegetables': 'خضروات',
    'Herbs': 'ورقيات',
    'Dates': 'تمور',
    'Legumes': 'بقوليات',
}

# The platform's official approved crop list, grouped by the same 5
# categories as Produce.category. This is the single source of truth for
# every crop name the app recognizes — the admin's crop-care picker reads
# it directly (see crops_list below) instead of depending on whatever
# produce farmers happen to have listed so far.
CROP_CATALOG = {
    'Vegetables': ['طماطم', 'خيار', 'باذنجان', 'بطاطس', 'جزر', 'ثوم', 'شمندر', 'بصل أحمر', 'كوسة', 'بصل أخضر'],
    'Fruits': ['تين', 'رمان', 'شمام', 'ليمون أخضر', 'بطيخ'],
    'Dates': ['سكري', 'خلاص', 'عجوة', 'صقعي', 'مجدول'],
    'Herbs': ['خس', 'نعناع', 'كراث', 'ملوخية', 'بقدونس', 'جرجير'],
    'Legumes': ['ذرة', 'قمح'],
}


def _require_admin(request):
    """Returns a JsonResponse to send back if the caller isn't a logged-in
    admin, or None if the request may proceed. Reuses the same Bearer-token
    check as GET /api/auth/me — see accounts/views.py."""
    try:
        role, _account = account_from_request(request)
    except ApiError as err:
        return JsonResponse({'detail': err.message}, status=err.status)
    if role != 'admin':
        return JsonResponse({'detail': 'Admin access required.'}, status=403)
    return None


def _require_buyer(request):
    """Returns (buyer_email, None) for a logged-in buyer, or (None,
    JsonResponse) with a 401/403 to send back otherwise. buyer_email here is
    always the authenticated account's own email — every buyer endpoint
    below acts on this value, never on a client-supplied one."""
    try:
        role, account = account_from_request(request)
    except ApiError as err:
        return None, JsonResponse({'detail': err.message}, status=err.status)
    if role != 'buyer':
        return None, JsonResponse({'detail': 'Buyer access required.'}, status=403)
    return account.email, None


def _forbidden_if_other_buyer(buyer_email, requested_email):
    """403 if the request explicitly names a different buyer than the
    authenticated one. The authenticated buyer_email is always what's
    actually used — this only catches an outright spoofing attempt (a
    mismatched buyer_email in the query/body) instead of silently ignoring
    it."""
    if requested_email and requested_email != buyer_email:
        return JsonResponse({'detail': "Cannot act on another buyer's data."}, status=403)
    return None


def _new_id():
    """A short unique id for the CharField(max_length=10) primary keys
    (OrderRequest, Rating) that have no auto-increment."""
    return uuid.uuid4().hex[:10]


def _relative_time_ar(moment):
    """A short Arabic "منذ ..." phrase for a datetime, same style as the
    text already used throughout the buyer screens."""
    if moment is None:
        return ''
    seconds = (datetime.now(timezone.utc) - moment).total_seconds()
    if seconds < 60:
        return 'الآن'
    minutes = int(seconds // 60)
    if minutes < 60:
        return 'منذ دقيقة' if minutes == 1 else f'منذ {minutes} دقائق'
    hours = minutes // 60
    if hours < 24:
        return 'منذ ساعة' if hours == 1 else f'منذ {hours} ساعات'
    days = hours // 24
    if days == 1:
        return 'منذ يوم'
    if days == 2:
        return 'منذ يومين'
    return f'منذ {days} أيام'


def _day_bucket_ar(moment):
    """Buckets a datetime into the 3 groups the notifications screen renders
    ('اليوم', 'أمس', 'هذا الأسبوع'). Anything older than yesterday lands in
    'هذا الأسبوع', since the screen has no "older" group."""
    if moment is None:
        return 'هذا الأسبوع'
    days = (datetime.now(timezone.utc).date() - moment.date()).days
    if days <= 0:
        return 'اليوم'
    if days == 1:
        return 'أمس'
    return 'هذا الأسبوع'


def _serialize_produce(item):
    return {
        'id': item.produce_id,
        'name': item.produce_name,
        'category': item.category,
        'price': float(item.price),
        'quantity': item.quantity,
        'unit': DEFAULT_UNIT,
        'farmer_email': item.farmer_email,
    }


def agreement_template_latest(request):
    """Returns the terms/policy text shown on the buyer's pledge screen
    (farmer terms, buyer terms, cancellation policy, legal terms).

    AgreementTemplate has no timestamp field, so "latest" means the row
    with the highest agreement_template_id (ids are assigned in order).
    """
    try:
        template = AgreementTemplate.objects.order_by('-agreement_template_id').first()
    except DatabaseError:
        # The AgreementTemplate migration hasn't been applied to this
        # database yet, so the table itself doesn't exist.
        return JsonResponse({'detail': 'Agreement template table not available.'}, status=503)

    if template is None:
        return JsonResponse({'detail': 'No agreement template found.'}, status=404)

    return JsonResponse({
        'agreement_template_id': template.agreement_template_id,
        'title': template.title,
        'terms_buyer': template.terms_buyer,
        'terms_farmer': template.terms_farmer,
        'cancellation_policy': template.cancellation_policy,
        'legal_terms': template.legal_terms,
    })


def produce_list(request):
    """GET /api/produce/ — every produce listing, for the buyer Home screen."""
    try:
        items = list(Produce.objects.all())
    except DatabaseError:
        return JsonResponse({'detail': 'Produce table not available.'}, status=503)

    return JsonResponse([_serialize_produce(item) for item in items], safe=False)


def _region_variants(region):
    """Every way a farmer's region can be stored for the region the app asks about. The
    official list (GET /api/weather/locations) writes "منطقة الرياض" / "المنطقة الشرقية", but
    the Farms tab asks for the bare name ("الرياض"), and older rows may hold the bare name.
    So the Farms tab finds farmers whichever way their region was saved."""
    region = region.strip()
    bare = re.sub(r'^(المنطقة|منطقة)\s+', '', region)
    return {region, bare, f'منطقة {bare}', f'المنطقة {bare}'}


def farms_list(request):
    """GET /api/farms/ — one endpoint, two filters:

    - ?region=<label>   farm profiles for the Farms tab (Figure 84).
    - ?produce_name=<x> farms that sell this one product, each with their
      own price for it, for the Produce Sellers screen (Figure 82).
    """
    region = request.GET.get('region')
    produce_name = request.GET.get('produce_name')

    try:
        farmers = list(
            Farmer.objects.filter(region__in=_region_variants(region)) if region else Farmer.objects.all()
        )
    except DatabaseError:
        return JsonResponse({'detail': 'Farmer table not available.'}, status=503)

    if produce_name:
        try:
            produce_by_farmer = {
                p.farmer_email: p for p in Produce.objects.filter(produce_name=produce_name)
            }
        except DatabaseError:
            return JsonResponse({'detail': 'Produce table not available.'}, status=503)

        results = []
        for farmer in farmers:
            produce = produce_by_farmer.get(farmer.email)
            if produce is None:
                continue
            results.append({
                'farm_id': farmer.email,
                'farm_name': farmer.farm_name,
                'region': farmer.region,
                'rating': float(farmer.rating) if farmer.rating is not None else 0,
                'phone': farmer.phone_num,
                'email': farmer.email,
                'price': float(produce.price),
                'unit': DEFAULT_UNIT,
            })
        return JsonResponse(results, safe=False)

    # One query for every farm's crops, not one query per farm.
    produce_by_email = {}
    try:
        for p in Produce.objects.filter(farmer_email__in=[f.email for f in farmers]):
            produce_by_email.setdefault(p.farmer_email, []).append(p)
    except DatabaseError:
        produce_by_email = {}

    results = []
    for farmer in farmers:
        produce_for_farmer = produce_by_email.get(farmer.email, [])
        specialties = sorted({CATEGORY_LABELS.get(p.category, p.category) for p in produce_for_farmer})
        results.append({
            'farm_id': farmer.email,
            'farm_name': farmer.farm_name,
            'owner_name': farmer.name,
            'region': farmer.region,
            'city': farmer.city,
            'rating': float(farmer.rating) if farmer.rating is not None else 0,
            'crop_count': len(produce_for_farmer),
            'specialties': specialties,
            'phone': farmer.phone_num,
            'email': farmer.email,
        })
    return JsonResponse(results, safe=False)


def farm_produce(request, farmer_email):
    """GET /api/farms/<farmer_email>/produce/ — one farm's own listings,
    for the Farm Produce screen (Figure 85)."""
    try:
        items = list(Produce.objects.filter(farmer_email=farmer_email))
    except DatabaseError:
        return JsonResponse({'detail': 'Produce table not available.'}, status=503)

    return JsonResponse([_serialize_produce(item) for item in items], safe=False)


def _serialize_orders(orders):
    """Order cards for the buyer. The farmers, crops and agreements of all the orders are
    loaded together (3 queries in total), not 3 queries per order: every query is a trip to
    the remote database, so a list of 20 orders used to mean about 60 trips."""
    if not orders:
        return []

    try:
        farmers = {}
        for farmer in Farmer.objects.filter(email__in={o.farmer_email for o in orders}):
            farmers.setdefault(farmer.email, farmer)
    except DatabaseError:
        farmers = {}
    try:
        crops = {}
        for produce in Produce.objects.filter(produce_id__in={o.produce_id for o in orders}):
            crops.setdefault(produce.produce_id, produce)
    except DatabaseError:
        crops = {}
    try:
        agreements = {}
        for agreement in SalesAgreement.objects.filter(request_id__in=[o.request_id for o in orders]):
            agreements.setdefault(agreement.request_id, agreement)
    except DatabaseError:
        agreements = {}

    try:
        my_ratings = {}
        for rating in Rating.objects.filter(
            buyer_email=orders[0].buyer_email,
            farmer_email__in={o.farmer_email for o in orders},
        ):
            my_ratings.setdefault(rating.farmer_email, int(rating.score))
    except DatabaseError:
        my_ratings = {}

    cards = []
    for order in orders:
        farmer = farmers.get(order.farmer_email)
        produce = crops.get(order.produce_id)
        agreement = agreements.get(order.request_id)
        cards.append({
            'id': order.request_id,
            'farm_name': farmer.farm_name if farmer else order.farmer_email,
            'produce_name': produce.produce_name if produce else order.produce_id,
            'quantity': order.quantity,
            'unit': DEFAULT_UNIT,
            'total_price': float(order.total_price),
            'relative_time': _relative_time_ar(order.date_created),
            'status': order.status.lower(),
            'phone': farmer.phone_num if farmer else '',
            'email': farmer.email if farmer else order.farmer_email,
            'agreement_date': agreement.date.isoformat() if agreement else None,
            # This buyer's current star rating of the farm (None until they rate it).
            'my_rating': my_ratings.get(order.farmer_email),
        })
    return cards


def _serialize_order(order):
    return _serialize_orders([order])[0]


@csrf_exempt
def orders_collection(request):
    """POST /api/orders/ — create a new order request.
    GET  /api/orders/?buyer_email=<x> — this buyer's order requests.

    Both act on the authenticated buyer (from the Bearer token), not on
    whatever buyer_email the request happens to include.
    """
    buyer_email, auth_error = _require_buyer(request)
    if auth_error:
        return auth_error

    if request.method == 'POST':
        try:
            payload = json.loads(request.body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({'detail': 'Invalid JSON body.'}, status=400)

        produce_name = payload.get('produce_name')
        farm_name = payload.get('farm_name')
        price = payload.get('price')
        quantity = payload.get('quantity')

        mismatch = _forbidden_if_other_buyer(buyer_email, payload.get('buyer_email'))
        if mismatch:
            return mismatch

        if not all([produce_name, farm_name]) or price is None or quantity is None:
            return JsonResponse({'detail': 'Missing required fields.'}, status=400)

        try:
            farmer = Farmer.objects.filter(farm_name=farm_name).first()
        except DatabaseError:
            return JsonResponse({'detail': 'Farmer table not available.'}, status=503)
        if farmer is None:
            return JsonResponse({'detail': f'No farm found named "{farm_name}".'}, status=404)

        try:
            produce = Produce.objects.filter(farmer_email=farmer.email, produce_name=produce_name).first()
        except DatabaseError:
            return JsonResponse({'detail': 'Produce table not available.'}, status=503)
        if produce is None:
            return JsonResponse(
                {'detail': f'Farm "{farm_name}" has no produce named "{produce_name}".'},
                status=404,
            )

        try:
            order = OrderRequest.objects.create(
                request_id=_new_id(),
                quantity=quantity,
                status='Pending',
                total_price=round(float(price) * float(quantity), 2),
                buyer_email=buyer_email,
                farmer_email=farmer.email,
                produce_id=produce.produce_id,
            )
        except DatabaseError:
            return JsonResponse({'detail': 'OrderRequest table not available.'}, status=503)

        return JsonResponse({'success': True, 'id': order.request_id}, status=201)

    mismatch = _forbidden_if_other_buyer(buyer_email, request.GET.get('buyer_email'))
    if mismatch:
        return mismatch

    try:
        orders = list(OrderRequest.objects.filter(buyer_email=buyer_email).order_by('-date_created'))
    except DatabaseError:
        return JsonResponse({'detail': 'OrderRequest table not available.'}, status=503)

    return JsonResponse(_serialize_orders(orders), safe=False)


def order_detail(request, request_id):
    """GET /api/orders/<request_id>/ — one order, for the pledge screen.
    Only the buyer who placed it may view it."""
    buyer_email, auth_error = _require_buyer(request)
    if auth_error:
        return auth_error

    try:
        order = OrderRequest.objects.filter(request_id=request_id).first()
    except DatabaseError:
        return JsonResponse({'detail': 'OrderRequest table not available.'}, status=503)

    if order is None:
        return JsonResponse({'detail': 'Order not found.'}, status=404)

    if order.buyer_email != buyer_email:
        return JsonResponse({'detail': "Cannot access another buyer's order."}, status=403)

    return JsonResponse(_serialize_order(order))


@csrf_exempt
def agreements_create(request):
    """POST /api/agreements/ — checks that the farmer has created the agreement for this
    buyer's order. It no longer creates one: the farmer does that with
    POST /api/farmer/agreements, so an agreement exists only once the farmer made it.
    """
    if request.method != 'POST':
        return JsonResponse({'detail': 'Method not allowed.'}, status=405)

    buyer_email, auth_error = _require_buyer(request)
    if auth_error:
        return auth_error

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'detail': 'Invalid JSON body.'}, status=400)

    request_id = payload.get('request_id')
    if not request_id:
        return JsonResponse({'detail': 'request_id is required.'}, status=400)

    try:
        order = OrderRequest.objects.filter(request_id=request_id).first()
    except DatabaseError:
        return JsonResponse({'detail': 'OrderRequest table not available.'}, status=503)
    if order is None:
        return JsonResponse({'detail': 'Order not found.'}, status=404)

    if order.buyer_email != buyer_email:
        return JsonResponse(
            {'detail': "Cannot create an agreement for another buyer's order."}, status=403
        )

    # The farmer creates the agreement (POST /api/farmer/agreements), not the buyer. Opening
    # "عرض التعهد" only checks that it exists.
    try:
        agreement = SalesAgreement.objects.filter(request_id=order.request_id).first()
    except DatabaseError:
        return JsonResponse({'detail': 'SalesAgreement table not available.'}, status=503)
    if agreement is None:
        return JsonResponse({'detail': 'The farmer has not created this agreement yet.'}, status=404)

    return JsonResponse({'success': True, 'date': agreement.date.isoformat(), 'created': False})


@csrf_exempt
def ratings_create(request):
    """POST /api/ratings/ — the buyer's rating for a farm, after an order."""
    if request.method != 'POST':
        return JsonResponse({'detail': 'Method not allowed.'}, status=405)

    buyer_email, auth_error = _require_buyer(request)
    if auth_error:
        return auth_error

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'detail': 'Invalid JSON body.'}, status=400)

    farm_name = payload.get('farm_name')
    farmer_email = payload.get('farmer_email')
    score = payload.get('score')

    mismatch = _forbidden_if_other_buyer(buyer_email, payload.get('buyer_email'))
    if mismatch:
        return mismatch

    if not (farmer_email or farm_name) or score is None:
        return JsonResponse({'detail': 'Missing required fields.'}, status=400)

    try:
        score = int(score)
    except (TypeError, ValueError):
        return JsonResponse({'detail': 'score must be a whole number from 1 to 5.'}, status=400)
    if not 1 <= score <= 5:
        return JsonResponse({'detail': 'score must be a whole number from 1 to 5.'}, status=400)

    # The farmer's email is the exact key; the farm name is only a fallback (names could repeat).
    try:
        if farmer_email:
            farmer = Farmer.objects.filter(email=farmer_email).first()
        else:
            farmer = Farmer.objects.filter(farm_name=farm_name).first()
    except DatabaseError:
        return JsonResponse({'detail': 'Farmer table not available.'}, status=503)
    if farmer is None:
        return JsonResponse({'detail': 'No such farm.'}, status=404)

    # One rating per buyer per farm: rating again replaces the old score.
    try:
        existing = list(Rating.objects.filter(buyer_email=buyer_email, farmer_email=farmer.email))
        if existing:
            existing[0].score = score
            existing[0].save(update_fields=['score'])
            # Older duplicates (from before this rule) would still count in the average.
            for duplicate in existing[1:]:
                duplicate.delete()
            return JsonResponse({'success': True, 'score': score}, status=200)
        Rating.objects.create(
            rating_id=_new_id(),
            score=score,
            buyer_email=buyer_email,
            farmer_email=farmer.email,
        )
    except DatabaseError:
        return JsonResponse({'detail': 'Rating table not available.'}, status=503)

    return JsonResponse({'success': True, 'score': score}, status=201)


def _serialize_buyer(buyer):
    return {
        'companyName': buyer.organization_name,
        'email': buyer.email,
        'phone': buyer.phone_num,
        'region': buyer.region,
        'city': buyer.city,
        'commercialRegistrationNumber': buyer.commercial_reg_no,
    }


@csrf_exempt
def buyer_detail(request):
    """GET/PATCH/DELETE /api/buyers/me/ — the logged-in buyer's own profile,
    identified by the Bearer token, not by a client-supplied buyer_email."""
    buyer_email, auth_error = _require_buyer(request)
    if auth_error:
        return auth_error

    if request.method == 'PATCH':
        try:
            payload = json.loads(request.body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({'detail': 'Invalid JSON body.'}, status=400)

        mismatch = _forbidden_if_other_buyer(buyer_email, payload.get('buyer_email'))
        if mismatch:
            return mismatch

        try:
            buyer = Buyer.objects.filter(email=buyer_email).first()
        except DatabaseError:
            return JsonResponse({'detail': 'Buyer table not available.'}, status=503)
        if buyer is None:
            return JsonResponse({'detail': 'Buyer not found.'}, status=404)

        if 'phone' in payload:
            buyer.phone_num = payload['phone']
        if 'region' in payload:
            buyer.region = payload['region']
        if 'city' in payload:
            buyer.city = payload['city']
        buyer.save()
        return JsonResponse({'success': True})

    mismatch = _forbidden_if_other_buyer(buyer_email, request.GET.get('buyer_email'))
    if mismatch:
        return mismatch

    try:
        buyer = Buyer.objects.filter(email=buyer_email).first()
    except DatabaseError:
        return JsonResponse({'detail': 'Buyer table not available.'}, status=503)
    if buyer is None:
        return JsonResponse({'detail': 'Buyer not found.'}, status=404)

    if request.method == 'DELETE':
        buyer.delete()
        return JsonResponse({'success': True})

    return JsonResponse(_serialize_buyer(buyer))


NOTIFICATION_DAYS = 7    # how far back the list goes
NOTIFICATION_LIMIT = 50  # most orders turned into notifications at once


def _order_notifications(order, farm_name, produce_name, agreement):
    """The notification cards for one order request. There is no Notification
    table: every card is built from the OrderRequest (and its SalesAgreement,
    if any). The id contains the type, so when an order changes status (for
    example pending -> accepted) its card is a new one, and unread again.
    Orders have no decision date, so the day group comes from when the order
    was sent."""
    day = _day_bucket_ar(order.date_created)
    detail = f'{produce_name}، {order.quantity} {DEFAULT_UNIT}'
    status = order.status.lower()
    texts = {
        'pending': ('تم إرسال طلبك', f'طلبك ({detail}) بانتظار رد {farm_name}.'),
        'accepted': ('تم قبول طلبك', f'وافق {farm_name} على طلبك ({detail}).'),
        'rejected': ('تم رفض طلبك', f'اعتذر {farm_name} عن طلبك ({detail}).'),
    }
    cards = []
    # Newest first: the agreement is created after the order is accepted, so its card goes
    # above the "accepted" card.
    if agreement is not None:
        cards.append({
            'id': f'{order.request_id}:agreement-created',
            'type': 'agreement-created',
            'title': 'تم إنشاء التعهد',
            'description': f'أنشأ {farm_name} تعهد طلبك ({detail}).',
            'relativeTime': '',
            'day': _day_bucket_ar(agreement.date),
            'read': False,
        })
    if status in texts:
        title, description = texts[status]
        cards.append({
            'id': f'{order.request_id}:{status}',
            'type': status,
            'title': title,
            'description': description,
            'relativeTime': '',
            'day': day,
            'read': False,
        })
    return cards


@csrf_exempt
def notifications_collection(request):
    """GET /api/notifications/ — this buyer's notifications, newest first,
    built from their order requests (last 30 days, at most 50 orders).
    Whether a card was read or deleted is kept on the buyer's phone, so every
    card is sent as unread."""
    if request.method != 'GET':
        return JsonResponse({'detail': 'Method not allowed.'}, status=405)

    buyer_email, auth_error = _require_buyer(request)
    if auth_error:
        return auth_error

    mismatch = _forbidden_if_other_buyer(buyer_email, request.GET.get('buyer_email'))
    if mismatch:
        return mismatch

    since = datetime.now(timezone.utc) - timedelta(days=NOTIFICATION_DAYS)
    try:
        orders = list(
            OrderRequest.objects.filter(buyer_email=buyer_email, date_created__gte=since)
            .order_by('-date_created', '-request_id')[:NOTIFICATION_LIMIT]
        )
        farms = dict(
            Farmer.objects.filter(email__in={o.farmer_email for o in orders})
            .values_list('email', 'farm_name')
        )
        crops = dict(
            Produce.objects.filter(produce_id__in={o.produce_id for o in orders})
            .values_list('produce_id', 'produce_name')
        )
        agreements = {
            a.request_id: a
            for a in SalesAgreement.objects.filter(request_id__in=[o.request_id for o in orders])
        }
    except DatabaseError:
        return JsonResponse({'detail': 'Notifications not available.'}, status=503)

    cards = []
    for order in orders:
        cards.extend(_order_notifications(
            order,
            farms.get(order.farmer_email, 'المزارع'),
            crops.get(order.produce_id, 'المحصول'),
            agreements.get(order.request_id),
        ))
    return JsonResponse(cards, safe=False)


def crops_list(request):
    """GET /api/crops/ — the platform's official approved crop list (see
    CROP_CATALOG), for the admin's crop picker on the "إضافة تعليمات العناية"
    screen. This is the fixed catalog, not a live query of whatever produce
    farmers have listed so far — those are two different things."""
    crops = [name for names in CROP_CATALOG.values() for name in names]
    return JsonResponse(crops, safe=False)


@csrf_exempt
def crop_care_create(request):
    """POST /api/crop-care/ — saves (or replaces) one crop's care
    instructions, from the admin's "حفظ التعليمات" button."""
    if request.method != 'POST':
        return JsonResponse({'detail': 'Method not allowed.'}, status=405)

    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'detail': 'Invalid JSON body.'}, status=400)

    crop = payload.get('crop')
    instructions = payload.get('instructions')
    admin_email = payload.get('admin_email', '')
    if not crop or not isinstance(instructions, list) or not instructions:
        return JsonResponse({'detail': 'crop and instructions are required.'}, status=400)

    try:
        produce = Produce.objects.filter(produce_name=crop).first()
    except DatabaseError:
        produce = None

    try:
        CropCare.objects.update_or_create(
            crop_name=crop,
            defaults={
                'instructions': '\n'.join(instructions),
                'admin_email': admin_email,
                'produce_id': produce.produce_id if produce else '',
            },
        )
    except DatabaseError:
        return JsonResponse({'detail': 'CropCare table not available.'}, status=503)

    return JsonResponse({'success': True}, status=201)


@csrf_exempt
def dataset_upload(request):
    """POST /api/datasets/upload/ — receives the admin's CSV file (as
    multipart/form-data, field name "file"), and stores it as one DataSet
    row plus one DataRecord row per data line.

    Expects a time column and a demand/quantity column somewhere in the
    header, matched the same way the app's own client-side CSV check does
    (see frontend/src/utils/csv-validation.ts) — just re-checked here since a
    real backend can't trust a client-side check alone.
    """
    if request.method != 'POST':
        return JsonResponse({'detail': 'Method not allowed.'}, status=405)

    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    uploaded = request.FILES.get('file')
    if uploaded is None:
        return JsonResponse({'detail': 'file is required.'}, status=400)

    try:
        text = uploaded.read().decode('utf-8-sig')
    except UnicodeDecodeError:
        return JsonResponse({'detail': 'File must be UTF-8 text.'}, status=400)

    rows = list(csv.reader(io.StringIO(text)))
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if len(rows) < 2:
        return JsonResponse({'detail': 'File has no data rows.'}, status=400)

    header = [cell.strip().lower() for cell in rows[0]]
    time_col = next((i for i, cell in enumerate(header) if any(k in cell for k in TIME_COLUMN_KEYWORDS)), None)
    demand_col = next((i for i, cell in enumerate(header) if any(k in cell for k in DEMAND_COLUMN_KEYWORDS)), None)
    if time_col is None or demand_col is None:
        return JsonResponse({'detail': 'File needs a time column and a demand/quantity column.'}, status=400)

    admin_email = request.POST.get('admin_email', '')

    parsed = []
    for row in rows[1:]:
        if time_col >= len(row) or demand_col >= len(row):
            continue
        try:
            record_date = date_parser.parse(row[time_col], dayfirst=True)
            if record_date.tzinfo is None:
                record_date = record_date.replace(tzinfo=timezone.utc)
            value = float(row[demand_col])
        except (ValueError, OverflowError):
            continue
        parsed.append((record_date, value))

    if not parsed:
        return JsonResponse({'detail': 'No valid data rows found.'}, status=400)

    dates = [p[0] for p in parsed]
    try:
        dataset = DataSet.objects.create(
            dataset_id=_new_id(),
            frequency='unspecified',
            type='Demand',
            start_date=min(dates),
            end_date=max(dates),
            record_count=len(parsed),
            valid=True,
            forecast_id='',
            admin_email=admin_email[:DATASET_ADMIN_EMAIL_MAX_LEN],
        )
    except DatabaseError:
        return JsonResponse({'detail': 'DataSet table not available.'}, status=503)

    try:
        DataRecord.objects.bulk_create(
            DataRecord(
                record_id=_new_id(),
                value=value,
                record_date=record_date,
                dataset_id=dataset.dataset_id,
            )
            for record_date, value in parsed
        )
    except DatabaseError:
        return JsonResponse({'detail': 'DataRecord table not available.'}, status=503)

    return JsonResponse({'success': True, 'dataset_id': dataset.dataset_id, 'record_count': len(parsed)}, status=201)
