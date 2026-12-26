"""Application-level encryption for sensitive fields.

AES-GCM provides confidentiality and integrity. Store the returned bytes as BYTEA.
For production, replace the single environment key with a KMS/HSM-backed key
management service and implement key rotation/versioning.
"""
import base64
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.config import settings

_NONCE_SIZE = 12
_AAD_PREFIX = b"medical-mis:v1:"


def _key() -> bytes:
    key = base64.b64decode(settings.data_encryption_key_b64, validate=True)
    if len(key) != 32:
        raise ValueError("DATA_ENCRYPTION_KEY_B64 must decode to exactly 32 bytes")
    return key


def encrypt_text(value: str, *, purpose: str) -> bytes:
    nonce = os.urandom(_NONCE_SIZE)
    aad = _AAD_PREFIX + purpose.encode("utf-8")
    ciphertext = AESGCM(_key()).encrypt(nonce, value.encode("utf-8"), aad)
    return b"\x01" + nonce + ciphertext


def decrypt_text(value: bytes, *, purpose: str) -> str:
    if not value or value[0] != 1:
        raise ValueError("Unsupported ciphertext format/version")
    nonce = value[1:1 + _NONCE_SIZE]
    ciphertext = value[1 + _NONCE_SIZE:]
    aad = _AAD_PREFIX + purpose.encode("utf-8")
    return AESGCM(_key()).decrypt(nonce, ciphertext, aad).decode("utf-8")
