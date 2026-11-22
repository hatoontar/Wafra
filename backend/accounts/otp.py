"""Reset-code helpers (no Django imports)."""
import hashlib
import hmac
import secrets


def generate_otp(length: int) -> str:
    return ''.join(secrets.choice('0123456789') for _ in range(length))


def hash_otp(email: str, otp: str, secret: str) -> str:
    """Only this keyed hash is stored, never the code itself."""
    message = f'otp:{email}:{otp}'.encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def otp_matches(computed_hash: str, stored_hash: str) -> bool:
    return bool(computed_hash) and bool(stored_hash) and hmac.compare_digest(
        computed_hash, stored_hash
    )
