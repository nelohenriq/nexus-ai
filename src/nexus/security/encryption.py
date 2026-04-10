"""Encryption utilities for security."""

import os
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from typing import Optional


class EncryptionManager:
    """Manage encryption/decryption of sensitive data."""

    def __init__(self):
        self._key: Optional[bytes] = None
        self._cipher: Optional[Fernet] = None

    def generate_key(self) -> str:
        """Generate a new encryption key."""
        key = Fernet.generate_key()
        return base64.urlsafe_b64encode(key).decode()

    def set_key(self, key: str) -> None:
        """Set the encryption key."""
        self._key = base64.urlsafe_b64decode(key)
        self._cipher = Fernet(self._key)

    def set_key_from_password(self, password: str, salt: Optional[bytes] = None) -> bytes:
        """Derive key from password."""
        if salt is None:
            salt = os.urandom(16)

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        self.set_key(key.decode())
        return salt

    def encrypt_string(self, plaintext: str) -> str:
        """Encrypt a string."""
        if not self._cipher:
            raise ValueError("Encryption key not set")
        encrypted = self._cipher.encrypt(plaintext.encode())
        return base64.urlsafe_b64encode(encrypted).decode()

    def decrypt_string(self, ciphertext: str) -> str:
        """Decrypt a string."""
        if not self._cipher:
            raise ValueError("Encryption key not set")
        decoded = base64.urlsafe_b64decode(ciphertext.encode())
        decrypted = self._cipher.decrypt(decoded)
        return decrypted.decode()
