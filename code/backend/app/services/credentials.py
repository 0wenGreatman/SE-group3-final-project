import hashlib
import uuid
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError


hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("Not-a-real-account-password")
DEMO_PASSWORD = "JoinPal-demo-2026!"


def uid():
    return str(uuid.uuid4())


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_matches(encoded, value):
    try:
        return hasher.verify(encoded, value)
    except (VerificationError, InvalidHashError):
        return False
