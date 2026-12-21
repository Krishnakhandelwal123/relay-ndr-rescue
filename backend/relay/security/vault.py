"""Authenticated, purpose-bound storage. No raw credential persistence."""

import hmac
import os
from uuid import UUID

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class Vault:
    def __init__(self, tenant: UUID, secret: bytes):
        if len(secret) != 32:
            raise ValueError("Expected a 32-byte transport secret")
        self.tenant = tenant
        self._tag = hmac.digest(secret, b"index:" + tenant.bytes, "sha256")
        self._cipher = AESGCM(hmac.digest(secret, b"cipher:" + tenant.bytes, "sha256"))

    def tag(self, scope: str, value: str) -> bytes:
        return hmac.digest(self._tag, scope.encode() + b":" + value.encode(), "sha256")

    def seal(self, scope: str, value: bytes) -> bytes:
        nonce = os.urandom(12)
        return nonce + self._cipher.encrypt(nonce, value, scope.encode())

    def open(self, scope: str, value: bytes) -> bytes:
        return self._cipher.decrypt(value[:12], value[12:], scope.encode())
