"""Admin password hashing and verification for the local application.

The password hash is stored in the database Settings table under
'AdminPasswordHash'. Only the hash is stored, never the plaintext password.

get_admin_password_hash() and set_admin_password_hash() remain available
from this module for existing callers. For new passwords, use
set_admin_password() and reset_admin_password().
"""

import base64
import hashlib
import hmac
import os

from DB import get_admin_password_hash, set_admin_password_hash


_ITERATIONS = 600_000
_MIN_PASSWORD_LENGTH = 8


def _hash_password(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("Password must be a string")
    if len(password) < _MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Admin password must be at least {_MIN_PASSWORD_LENGTH} characters long"
        )

    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _ITERATIONS
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    digest_b64 = base64.b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256${_ITERATIONS}${salt_b64}${digest_b64}"


def verify_admin_password(password: str) -> bool:
    """Check a plaintext password against the stored PBKDF2-SHA256 hash."""
    if not isinstance(password, str):
        return False

    stored = get_admin_password_hash()
    if stored is None:
        return False

    try:
        method, count, salt_b64, digest_b64 = stored.split("$")
        if method != "pbkdf2_sha256":
            return False
        iterations = int(count)
        if not 1 <= iterations <= 2_000_000:
            return False
        salt = base64.b64decode(salt_b64, validate=True)
        expected_digest = base64.b64decode(digest_b64, validate=True)
        if len(salt) != 16 or len(expected_digest) != 32:
            return False
    except (ValueError, TypeError):
        return False

    actual_digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual_digest, expected_digest)


def set_admin_password(password: str) -> None:
    """Set the initial admin password; refuse to overwrite one already set."""
    if get_admin_password_hash() is not None:
        raise ValueError("An admin password already exists. Use reset_admin_password().")
    set_admin_password_hash(_hash_password(password))


def reset_admin_password(current_password: str, new_password: str) -> None:
    """Replace the password only when the current password is correct."""
    if get_admin_password_hash() is None:
        raise ValueError("No admin password exists. Use set_admin_password().")
    if not verify_admin_password(current_password):
        raise ValueError("Current admin password is incorrect")
    set_admin_password_hash(_hash_password(new_password))