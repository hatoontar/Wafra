"""Tests for the helpers that don't need Django or a database."""
import unittest

from .otp import generate_otp, hash_otp, otp_matches
from .validators import (
    is_strong_password,
    is_valid_saudi_phone,
    normalize_phone,
    phone_variants,
)


class PasswordRulesTests(unittest.TestCase):
    def test_accepts_strong_passwords(self):
        for pw in ('Test@1234', 'Abcdef1#', 'Zz9!zzzz'):
            self.assertTrue(is_strong_password(pw), pw)

    def test_rejects_each_missing_rule(self):
        cases = {
            'Te@1': 'too short',
            'TEST@1234': 'no lowercase',
            'test@1234': 'no uppercase',
            'Test@abcd': 'no digit',
            'Test12345': 'no special character',
            'abc123': 'weak',
            '': 'empty',
        }
        for pw, why in cases.items():
            self.assertFalse(is_strong_password(pw), why)

    def test_arabic_digits_do_not_count_as_digits(self):
        self.assertFalse(is_strong_password('Test@٠١٢٣'))


class PhoneTests(unittest.TestCase):
    FORMATS = ('0501234567', '501234567', '+966501234567', '966501234567', '+966 50 123 4567')

    def test_valid_formats(self):
        for p in self.FORMATS:
            self.assertTrue(is_valid_saudi_phone(p), p)

    def test_invalid_numbers(self):
        for p in ('', 'abc', '0401234567', '050123456', '05012345678', '+971501234567'):
            self.assertFalse(is_valid_saudi_phone(p), p)

    def test_arabic_indic_digits(self):
        self.assertTrue(is_valid_saudi_phone('٠٥٠١٢٣٤٥٦٧'))
        self.assertEqual(normalize_phone('٠٥٠١٢٣٤٥٦٧'), '0501234567')

    def test_every_format_normalizes_to_the_same_number(self):
        for p in self.FORMATS:
            self.assertEqual(normalize_phone(p), '0501234567', p)

    def test_variants_cover_other_stored_formats(self):
        self.assertEqual(
            phone_variants('0501234567'),
            {'0501234567', '501234567', '966501234567', '+966501234567'},
        )


class OtpTests(unittest.TestCase):
    def test_generate_digits_only_with_requested_length(self):
        for length in (4, 6, 8):
            for _ in range(50):
                code = generate_otp(length)
                self.assertEqual(len(code), length)
                self.assertTrue(code.isdigit())

    def test_hash_matches_only_for_same_email_code_and_secret(self):
        secret = 's' * 50
        stored = hash_otp('a@test.com', '1234', secret)
        self.assertTrue(otp_matches(hash_otp('a@test.com', '1234', secret), stored))
        self.assertFalse(otp_matches(hash_otp('a@test.com', '1235', secret), stored))
        self.assertFalse(otp_matches(hash_otp('b@test.com', '1234', secret), stored))
        self.assertFalse(otp_matches(hash_otp('a@test.com', '1234', 't' * 50), stored))

    def test_empty_never_matches(self):
        self.assertFalse(otp_matches('', ''))
        self.assertFalse(otp_matches('abc', ''))


if __name__ == '__main__':
    unittest.main()
