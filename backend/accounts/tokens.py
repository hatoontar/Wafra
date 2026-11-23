"""Login tokens, using Django's built-in signing (no extra package needed)."""
import hashlib
import hmac

from django.conf import settings
from django.core import signing

_SALT = 'wafra.auth.token'


def password_fingerprint(password_hash: str) -> str:
    """Changes whenever the password changes, so old tokens stop working after a reset.
    It is a keyed hash, so the token reveals nothing about the real password hash."""
    return hmac.new(
        settings.SECRET_KEY.encode(), password_hash.encode(), hashlib.sha256
    ).hexdigest()[:16]


def make_token(email: str, role: str, password_hash: str) -> str:
    return signing.dumps(
        {'e': email, 'r': role, 'v': password_fingerprint(password_hash)}, salt=_SALT
    )


def read_token(token: str, max_age: int) -> dict:
    """Raises signing.BadSignature (or SignatureExpired) when invalid."""
    return signing.loads(token, salt=_SALT, max_age=max_age)
