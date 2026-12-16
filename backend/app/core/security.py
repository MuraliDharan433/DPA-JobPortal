import datetime as dt
import hashlib
import hmac
import os
import secrets
import jwt
from app.core.db import DATA_DIR

_SECRET_FILE = os.path.join(DATA_DIR, "secret.key")


def _secret() -> str:
    if os.environ.get("JWT_SECRET"):
        return os.environ["JWT_SECRET"]
    if not os.path.exists(_SECRET_FILE):
        with open(_SECRET_FILE, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(_SECRET_FILE, 0o600)
    return open(_SECRET_FILE).read().strip()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return "pbkdf2$%s$%s" % (salt, h)


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
    except ValueError:
        return False
    cand = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(cand, h)


def create_token(user_id: int, days: int = 14) -> str:
    exp = dt.datetime.utcnow() + dt.timedelta(days=days)
    return jwt.encode({"sub": str(user_id), "exp": exp}, _secret(), algorithm="HS256")


def decode_token(token: str):
    try:
        return int(jwt.decode(token, _secret(), algorithms=["HS256"])["sub"])
    except Exception:
        return None


def create_state(provider: str) -> str:
    exp = dt.datetime.utcnow() + dt.timedelta(minutes=10)
    return jwt.encode({"p": provider, "n": secrets.token_hex(8), "exp": exp}, _secret(), algorithm="HS256")


def verify_state(state: str, provider: str) -> bool:
    try:
        return jwt.decode(state, _secret(), algorithms=["HS256"]).get("p") == provider
    except Exception:
        return False
