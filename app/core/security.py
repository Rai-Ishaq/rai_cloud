from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


def encrypt_token(token: str) -> str:
    """Simple XOR-based encryption for storing sensitive tokens in DB."""
    key = settings.SECRET_KEY[:32]
    encrypted = []
    for i, char in enumerate(token):
        encrypted.append(chr(ord(char) ^ ord(key[i % len(key)])))
    import base64
    return base64.b64encode("".join(encrypted).encode()).decode()


def decrypt_token(encrypted: str) -> str:
    import base64
    key = settings.SECRET_KEY[:32]
    decoded = base64.b64decode(encrypted).decode()
    decrypted = []
    for i, char in enumerate(decoded):
        decrypted.append(chr(ord(char) ^ ord(key[i % len(key)])))
    return "".join(decrypted)
