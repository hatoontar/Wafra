import json
import logging
import re
from functools import wraps

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from forecasting.location_validation import (
    LOCATION_INVALID,
    LOCATION_UNAVAILABLE,
    check_location,
)
from forecasting.models import Admin, Buyer, Farmer
from forecasting.weather_responses import LOCATIONS_UNAVAILABLE

from .emails import send_otp_email
from .otp import generate_otp, hash_otp, otp_matches
from .tokens import make_token, password_fingerprint, read_token
from .validators import (
    is_strong_password,
    is_valid_saudi_phone,
    normalize_phone,
    phone_variants,
)

logger = logging.getLogger(__name__)

# ---------- settings (all optional, put them in settings.py to change) ----------

OTP_LENGTH = getattr(settings, 'OTP_LENGTH', 4)
OTP_TTL_MINUTES = getattr(settings, 'OTP_TTL_MINUTES', 10)
OTP_MAX_ATTEMPTS = getattr(settings, 'OTP_MAX_ATTEMPTS', 5)
OTP_RESEND_SECONDS = getattr(settings, 'OTP_RESEND_SECONDS', 60)
TOKEN_MAX_AGE = getattr(settings, 'AUTH_TOKEN_MAX_AGE', 7 * 24 * 3600)
RATE_LIMIT_MAX = getattr(settings, 'AUTH_RATE_LIMIT_MAX', 100)  # per IP per 15 minutes
RATE_LIMIT_WINDOW = 15 * 60


# ---------- errors and request helpers ----------

class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def invalid_data():
    return ApiError(400, 'VALIDATION', 'البيانات المدخلة غير صحيحة')


def account_not_found():
    return ApiError(404, 'ACCOUNT_NOT_FOUND', 'لا يوجد حساب مرتبط بهذا البريد الإلكتروني')


def json_error(status, code, message):
    return JsonResponse({'error': {'code': code, 'message': message}}, status=status)


def rate_limit(request, scope='auth', limit=None):
    """Simple per-IP limit. Uses Django's cache: fine for one server process.
    For production with several processes, configure a shared cache (Redis, ...).

    Each `scope` has its own counter per IP (for example 'auth', 'weather',
    'locations'), so busy endpoints in one scope do not use up the budget of another.
    `limit` is the maximum number of requests per 15 minutes; when it is None the
    default (RATE_LIMIT_MAX, 100) is used."""
    max_requests = RATE_LIMIT_MAX if limit is None else limit
    ip = request.META.get('REMOTE_ADDR', 'unknown')
    key = f'{scope}-rate:{ip}'
    cache.add(key, 0, RATE_LIMIT_WINDOW)
    try:
        count = cache.incr(key)
    except ValueError:  # the key expired between add() and incr()
        cache.set(key, 1, RATE_LIMIT_WINDOW)
        count = 1
    if count > max_requests:
        raise ApiError(429, 'TOO_MANY_REQUESTS', 'محاولات كثيرة، يرجى المحاولة لاحقًا')


def endpoint(method, scope='auth', limit=None):
    """JSON endpoint: one HTTP method, no CSRF (the app does not use cookies),
    rate limited, and ApiError becomes a clean JSON error.

    @endpoint('POST')                                  -> auth scope, default limit
    @endpoint('GET', scope='weather', limit=120)       -> its own counter, 120 / 15 min
    @endpoint(('GET', 'POST'), scope='farmer')         -> several methods, one view

    `method` is one HTTP method or a tuple of them; the view can read request.method.
    """
    allowed = (method,) if isinstance(method, str) else tuple(method)

    def decorator(view):
        @csrf_exempt
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in allowed:
                return json_error(405, 'METHOD_NOT_ALLOWED', 'طريقة الطلب غير مسموحة')
            try:
                rate_limit(request, scope, limit)
                return view(request, *args, **kwargs)
            except ApiError as err:
                return json_error(err.status, err.code, err.message)

        return wrapper

    return decorator


def read_json(request):
    try:
        data = json.loads(request.body or b'{}')
    except (ValueError, UnicodeDecodeError):
        raise invalid_data()
    if not isinstance(data, dict):
        raise invalid_data()
    return data


def get_text(data, key, max_len, required=True, min_len=1):
    value = data.get(key)
    value = value.strip() if isinstance(value, str) else ''
    if not value:
        if required:
            raise invalid_data()
        return ''
    if len(value) < min_len or len(value) > max_len:
        raise invalid_data()
    return value


def get_email(data):
    email = get_text(data, 'email', 100).lower()
    try:
        validate_email(email)
    except ValidationError:
        raise invalid_data()
    return email


def get_password(data, key='password'):
    value = data.get(key)
    if not isinstance(value, str) or not value or len(value) > 128:
        raise invalid_data()
    return value


def require_strong(password):
    if not is_strong_password(password):
        raise ApiError(400, 'WEAK_PASSWORD', 'يرجى اختيار كلمة مرور تستوفي متطلبات الأمان')


def require_valid_location(region, city):
    """The (region, city) pair must be one of the pairs listed by GET /api/weather/locations.
    A wrong pair is 400 VALIDATION; if the list cannot be loaded it is 503 LOCATIONS_UNAVAILABLE."""
    result = check_location(region=region, city=city)
    if result == LOCATION_UNAVAILABLE:
        raise ApiError(*LOCATIONS_UNAVAILABLE)
    if result == LOCATION_INVALID:
        raise ApiError(400, 'VALIDATION', 'المدينة غير مدرجة ضمن المنطقة المختارة')


def get_otp(data):
    otp = data.get('otp')
    otp = otp.strip() if isinstance(otp, str) else ''
    if not re.fullmatch(r'[0-9]{1,8}', otp):
        raise ApiError(400, 'INVALID_OTP', 'رمز التحقق غير صحيح أو منتهي الصلاحية')
    return otp


# ---------- accounts (Farmer and Buyer tables) ----------

def find_account(email):
    """Returns (role, account) or (None, None). Email is the primary key of all three tables."""
    farmer = Farmer.objects.filter(email__iexact=email).first()
    if farmer:
        return 'farmer', farmer
    buyer = Buyer.objects.filter(email__iexact=email).first()
    if buyer:
        return 'buyer', buyer
    admin = Admin.objects.filter(email__iexact=email).first()
    if admin:
        return 'admin', admin
    return None, None


def public_user(role, account):
    """What the app receives. Never includes the password hash."""
    if role == 'farmer':
        return {
            'id': account.email,
            'role': 'farmer',
            'name': account.name,
            'email': account.email,
            'phone': account.phone_num,
            'farmName': account.farm_name,
            'region': account.region,
            'city': account.city,
            'address': account.address or None,
            'registrationNumber': account.agricultural_reg_no or None,
        }
    if role == 'admin':
        return {
            'id': account.email,
            'role': 'admin',
            'name': 'مدير النظام',
            'email': account.email,
            'phone': None,
            'farmName': None,
            'region': None,
            'city': None,
            'address': None,
            'registrationNumber': None,
        }
    return {
        'id': account.email,
        'role': 'buyer',
        'name': account.organization_name,
        'email': account.email,
        'phone': account.phone_num,
        'farmName': None,
        'region': account.region,
        'city': account.city,
        'address': None,
        'registrationNumber': account.commercial_reg_no or None,
    }


def auth_response(role, account, status=200):
    token = make_token(account.email, role, account.hash_password)
    return JsonResponse({'token': token, 'user': public_user(role, account)}, status=status)


def duplicate_exists(email, phone, role, registration_number):
    if (
        Farmer.objects.filter(email__iexact=email).exists()
        or Buyer.objects.filter(email__iexact=email).exists()
    ):
        return True

    variants = phone_variants(phone)
    if (
        Farmer.objects.filter(phone_num__in=variants).exists()
        or Buyer.objects.filter(phone_num__in=variants).exists()
    ):
        return True

    if registration_number:
        if role == 'farmer':
            return Farmer.objects.filter(agricultural_reg_no=registration_number).exists()
        return Buyer.objects.filter(commercial_reg_no=registration_number).exists()

    return False


def duplicate_error():
    return ApiError(
        409,
        'DUPLICATE_DATA',
        'البريد الإلكتروني أو رقم الجوال أو رقم التسجيل مستخدم مسبقًا',
    )


# Used so "unknown email" and "wrong password" take about the same time.
_dummy_hash = None


def dummy_hash():
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = make_password('not-a-real-password-Aa1!')
    return _dummy_hash


# ---------- POST /api/auth/register ----------

@endpoint('POST')
def register(request):
    data = read_json(request)

    role = data.get('role')
    if role not in ('farmer', 'buyer'):
        raise invalid_data()

    email = get_email(data)

    phone_raw = get_text(data, 'phone', 20)
    if not is_valid_saudi_phone(phone_raw):
        raise invalid_data()
    phone = normalize_phone(phone_raw)

    region = get_text(data, 'region', 50)
    city = get_text(data, 'city', 50)
    registration_number = get_text(data, 'registrationNumber', 20, required=False)
    password = get_password(data)

    if role == 'farmer':
        name = get_text(data, 'name', 50, min_len=2)
        farm_name = get_text(data, 'farmName', 100)
        address = get_text(data, 'address', 50, required=False)
    else:  # buyer: name is the company name; the commercial number is required
        name = get_text(data, 'name', 100, min_len=2)
        if not registration_number:
            raise invalid_data()

    require_strong(password)
    require_valid_location(region, city)
    password_hash = make_password(password)

    try:
        with transaction.atomic():
            if duplicate_exists(email, phone, role, registration_number):
                raise duplicate_error()

            if role == 'farmer':
                account = Farmer.objects.create(
                    name=name,
                    farm_name=farm_name,
                    email=email,
                    hash_password=password_hash,
                    phone_num=phone,
                    city=city,
                    region=region,
                    address=address,
                    agricultural_reg_no=registration_number,
                )
            else:
                account = Buyer.objects.create(
                    organization_name=name,
                    email=email,
                    hash_password=password_hash,
                    phone_num=phone,
                    city=city,
                    region=region,
                    commercial_reg_no=registration_number,
                )
    except IntegrityError:
        # two sign-ups with the same email at the same moment
        raise duplicate_error()

    return auth_response(role, account, status=201)


# ---------- POST /api/auth/login ----------

@endpoint('POST')
def login(request):
    data = read_json(request)
    email = get_email(data)
    password = get_password(data)

    role, account = find_account(email)
    stored_hash = account.hash_password if account else dummy_hash()
    password_ok = check_password(password, stored_hash)

    # Same answer for "no such account" and "wrong password" on purpose.
    if account is None or not password_ok:
        raise ApiError(
            401,
            'INVALID_CREDENTIALS',
            'بيانات تسجيل الدخول غير صحيحة. يرجى التحقق من البريد الإلكتروني وكلمة المرور',
        )

    return auth_response(role, account)


# ---------- GET /api/auth/me ----------

def account_from_request(request):
    header = request.META.get('HTTP_AUTHORIZATION', '')
    if not header.startswith('Bearer '):
        raise ApiError(401, 'UNAUTHORIZED', 'يرجى تسجيل الدخول')

    try:
        payload = read_token(header[7:], TOKEN_MAX_AGE)
        email, role, fingerprint = payload['e'], payload['r'], payload['v']
    except (signing.BadSignature, KeyError, TypeError):
        raise ApiError(401, 'UNAUTHORIZED', 'انتهت الجلسة، يرجى تسجيل الدخول مرة أخرى')

    found_role, account = find_account(email)
    # A password change invalidates tokens issued before it.
    if (
        account is None
        or found_role != role
        or password_fingerprint(account.hash_password) != fingerprint
    ):
        raise ApiError(401, 'UNAUTHORIZED', 'انتهت الجلسة، يرجى تسجيل الدخول مرة أخرى')

    return role, account


@endpoint('GET')
def me(request):
    role, account = account_from_request(request)
    return JsonResponse({'user': public_user(role, account)})


# ---------- PATCH /api/auth/me/location ----------

@endpoint('PATCH')
def update_location(request):
    """Changes the region and city of the logged-in farmer or buyer. Both are required,
    and must be a pair from the locations list. Nothing else can be changed here."""
    role, account = account_from_request(request)
    data = read_json(request)

    region = get_text(data, 'region', 50)
    city = get_text(data, 'city', 50)
    require_valid_location(region, city)

    account.region = region
    account.city = city
    account.save(update_fields=['region', 'city'])

    return JsonResponse({'user': public_user(role, account)})


# ---------- password reset (under /api/auth/): forgot-password -> verify-otp -> reset-password ----------
#
# The reset code is kept in Django's cache (memory), not in the database, so no extra
# table is needed. It disappears after OTP_TTL_MINUTES, or if the server restarts
# (the user then simply asks for a new code).

OTP_TTL_SECONDS = OTP_TTL_MINUTES * 60


def code_key(email):
    return f'pwreset:code:{email}'  # the keyed hash of the code, never the code itself


def tries_key(email):
    return f'pwreset:tries:{email}'  # how many guesses were used


def sent_key(email):
    return f'pwreset:sent:{email}'  # exists while a new code may not be requested yet


def clear_reset(email):
    cache.delete_many([code_key(email), tries_key(email), sent_key(email)])


@endpoint('POST')
def forgot_password(request):
    data = read_json(request)
    email = get_email(data)

    role, account = find_account(email)
    if account is None:
        raise account_not_found()

    key_email = account.email

    # Don't let someone trigger a flood of emails to one inbox.
    if cache.get(sent_key(key_email)):
        raise ApiError(429, 'TOO_MANY_REQUESTS', 'يرجى الانتظار قليلًا قبل طلب رمز جديد')

    otp = generate_otp(OTP_LENGTH)

    # Only the newest code is valid: storing a new one replaces the old one.
    cache.set(code_key(key_email), hash_otp(key_email, otp, settings.SECRET_KEY), OTP_TTL_SECONDS)
    cache.set(tries_key(key_email), 0, OTP_TTL_SECONDS)
    cache.set(sent_key(key_email), 1, OTP_RESEND_SECONDS)

    try:
        send_otp_email(key_email, otp, OTP_TTL_MINUTES)
    except Exception:
        logger.exception('Failed to send OTP email')
        # Let the user retry straight away
        clear_reset(key_email)
        raise ApiError(502, 'EMAIL_FAILED', 'تعذر إرسال رمز التحقق، حاول مرة أخرى')

    return JsonResponse({'ok': True})


def check_otp(email, otp):
    """Returns 'ok', 'invalid' or 'locked'.

    Every guess is counted BEFORE it is checked, so many guesses sent at the same moment
    still cannot get more than OTP_MAX_ATTEMPTS tries. A correct guess is not held against
    the user: verify-otp and reset-password both check the same code."""
    stored_hash = cache.get(code_key(email))
    if stored_hash is None:  # never requested, expired, used, or server restarted
        return 'invalid'

    key = tries_key(email)
    cache.add(key, 0, OTP_TTL_SECONDS)
    try:
        tries = cache.incr(key)
    except ValueError:  # expired between add() and incr()
        cache.set(key, 1, OTP_TTL_SECONDS)
        tries = 1

    if tries > OTP_MAX_ATTEMPTS:
        return 'locked'

    if otp_matches(hash_otp(email, otp, settings.SECRET_KEY), stored_hash):
        try:
            cache.decr(key)
        except ValueError:
            pass
        return 'ok'

    return 'invalid'


def raise_for_otp_status(status):
    if status == 'locked':
        raise ApiError(
            429,
            'TOO_MANY_ATTEMPTS',
            'تجاوزت عدد المحاولات المسموحة، يرجى طلب رمز جديد',
        )
    if status == 'invalid':
        raise ApiError(400, 'INVALID_OTP', 'رمز التحقق غير صحيح أو منتهي الصلاحية')


@endpoint('POST')
def verify_otp(request):
    data = read_json(request)
    email = get_email(data)
    otp = get_otp(data)

    _, account = find_account(email)
    if account is None:
        raise account_not_found()

    raise_for_otp_status(check_otp(account.email, otp))

    return JsonResponse({'ok': True})


@endpoint('POST')
def reset_password(request):
    data = read_json(request)
    email = get_email(data)
    otp = get_otp(data)
    new_password = get_password(data, 'newPassword')
    require_strong(new_password)

    _, account = find_account(email)
    if account is None:
        raise account_not_found()

    # The code is checked again here, so this endpoint is safe on its own.
    status = check_otp(account.email, otp)
    raise_for_otp_status(status)

    account.hash_password = make_password(new_password)
    account.save(update_fields=['hash_password'])
    clear_reset(account.email)  # a code can be used only once

    return JsonResponse({'ok': True})
