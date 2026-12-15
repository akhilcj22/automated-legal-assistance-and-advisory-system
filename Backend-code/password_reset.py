"""Password reset code helpers. Never store or log the raw code."""
import hashlib
import hmac
import secrets


def generate_reset_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_reset_code(code, secret):
    return hmac.new(secret.encode("utf-8"), code.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_reset_code(code, expected_hash, secret):
    if not isinstance(code, str) or not isinstance(expected_hash, str):
        return False
    return hmac.compare_digest(hash_reset_code(code, secret), expected_hash)


def is_valid_new_password(password):
    return isinstance(password, str) and 10 <= len(password) <= 128
