import base64
import hashlib
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Tuple

import bcrypt
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with a random salt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def create_access_token(subject: str, extra_claims: Dict[str, Any] | None = None) -> str:
    """Create a signed JWT access token for a user ID subject."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: Dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "exp": expire,
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )


def _derive_aes_key(master_key: str) -> bytes:
    """Derive a 32-byte AES-256 key from the configured server-side master key."""
    return hashlib.sha256(master_key.encode("utf-8")).digest()


def encrypt_secret(plaintext: str) -> Tuple[bytes, bytes, str]:
    """
    Encrypt an API key using AES-256-GCM.
    Returns (ciphertext, nonce, masked_hint).
    """
    settings = get_settings()
    aesgcm = AESGCM(_derive_aes_key(settings.MASTER_ENCRYPTION_KEY))
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    masked_hint = mask_secret(plaintext)
    return ciphertext, nonce, masked_hint


def decrypt_secret(ciphertext: bytes, nonce: bytes) -> str:
    """Decrypt an AES-256-GCM encrypted API key in memory."""
    settings = get_settings()
    aesgcm = AESGCM(_derive_aes_key(settings.MASTER_ENCRYPTION_KEY))
    plaintext_bytes = aesgcm.decrypt(nonce, ciphertext, None)
    return plaintext_bytes.decode("utf-8")


def mask_secret(secret: str) -> str:
    """Return a non-reversible masked preview of a credential."""
    cleaned = secret.strip()
    if len(cleaned) <= 8:
        return "••••••••"
    return f"{cleaned[:4]}••••{cleaned[-4:]}"
