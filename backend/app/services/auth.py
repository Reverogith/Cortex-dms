from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from jose import JWTError, jwt

from app.config import settings

_ph = PasswordHasher()


# ---------------------------------------------------------------------------
# Passwort
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    """Gibt einen argon2-Hash des Passworts zurück."""
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Gibt True zurück, wenn plain zum Hash passt."""
    try:
        return _ph.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


# ---------------------------------------------------------------------------
# JWT-Token
# ---------------------------------------------------------------------------

ALGORITHM = "HS256"


def create_access_token(data: dict) -> str:
    """Erzeugt einen signierten JWT mit Ablaufzeitpunkt."""
    payload = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.token_expire_minutes)
    payload["exp"] = expire
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    """
    Dekodiert und validiert den JWT.
    Wirft jose.JWTError bei ungültigem oder abgelaufenem Token.
    """
    return jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
