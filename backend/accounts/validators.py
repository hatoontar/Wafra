"""Pure helper functions (no Django imports, so they are easy to test)."""
import re

_ARABIC_INDIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
_SAUDI_MOBILE = re.compile(r'^(?:\+?966|0)?5[0-9]{8}$')


def _clean_phone(phone: str) -> str:
    return re.sub(r'[\s\-()]', '', phone.translate(_ARABIC_INDIC_DIGITS))


def is_valid_saudi_phone(phone: str) -> bool:
    """05XXXXXXXX, 5XXXXXXXX, +9665XXXXXXXX or 9665XXXXXXXX."""
    return bool(_SAUDI_MOBILE.match(_clean_phone(phone)))


def normalize_phone(phone: str) -> str:
    """Every accepted format becomes 05XXXXXXXX (this is what we store)."""
    return '0' + re.sub(r'^(?:\+?966|0)', '', _clean_phone(phone))


def phone_variants(canonical: str) -> set:
    """Other ways the same number might already be stored in the database."""
    nine = canonical[1:]
    return {canonical, nine, '966' + nine, '+966' + nine}


def is_strong_password(password: str) -> bool:
    """Same rules as the app: 8+ chars, lowercase, uppercase, digit, special character."""
    return (
        len(password) >= 8
        and re.search(r'[a-z]', password) is not None
        and re.search(r'[A-Z]', password) is not None
        and re.search(r'[0-9]', password) is not None
        and re.search(r'[^A-Za-z0-9]', password) is not None
    )
