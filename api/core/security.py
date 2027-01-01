
import hashlib
import secrets

from passlib.context import CryptContext
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from api.core.config import settings

# Password hashing configuration
pwd_context = CryptContext(schemes=["bcrypt"],deprecated="auto")


def hash_password(password: str) -> str:
    """Convert plain password into a secure hash."""
    return pwd_context.hash(password)


def verify_password(plain_password: str,hashed_password: str) -> bool:
    """Verify password against stored hash."""
    return pwd_context.verify(plain_password,hashed_password)

def generate_password_reset_token():
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    return token, token_hash

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode( to_encode,settings.SECRET_KEY,algorithm=settings.ALGORITHM)


def decode_access_token(token: str):
    try:
        payload = jwt.decode(token,settings.SECRET_KEY,algorithms=[settings.ALGORITHM])
        return payload

    except JWTError:
        return None

