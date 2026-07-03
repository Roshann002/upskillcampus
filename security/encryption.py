"""
Encryption module for Password Manager.
Uses Fernet (AES-128 CBC) symmetric encryption via the cryptography library.
The encryption key is derived from the master password using PBKDF2-HMAC-SHA256.
"""

import os
import base64
import logging
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend

logger = logging.getLogger(__name__)


class EncryptionManager:
    """
    Handles all encryption and decryption operations.
    Key is derived from the master password - never stored directly.
    """

    # PBKDF2 iteration count (NIST recommends >= 310,000 for SHA-256)
    ITERATIONS = 390_000
    KEY_LENGTH = 32  # 256 bits

    def __init__(self):
        self._fernet: Fernet | None = None
        self._salt: bytes | None = None

    # ------------------------------------------------------------------
    # Key derivation
    # ------------------------------------------------------------------

    def derive_key(self, master_password: str, salt: bytes) -> bytes:
        """Derive a 256-bit key from the master password using PBKDF2-HMAC-SHA256."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=self.KEY_LENGTH,
            salt=salt,
            iterations=self.ITERATIONS,
            backend=default_backend(),
        )
        raw_key = kdf.derive(master_password.encode("utf-8"))
        # Fernet requires a URL-safe base64-encoded 32-byte key
        return base64.urlsafe_b64encode(raw_key)

    def initialize(self, master_password: str, salt: bytes | None = None) -> bytes:
        """
        Initialize the Fernet cipher with a key derived from the master password.
        If no salt is provided a new one is generated (first-time setup).
        Returns the salt so it can be persisted.
        """
        if salt is None:
            salt = os.urandom(16)
        self._salt = salt
        key = self.derive_key(master_password, salt)
        self._fernet = Fernet(key)
        # Scrub key from memory immediately
        del key
        return salt

    def clear(self):
        """Wipe the Fernet instance from memory on logout."""
        self._fernet = None
        self._salt = None

    # ------------------------------------------------------------------
    # Encrypt / Decrypt
    # ------------------------------------------------------------------

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a UTF-8 string and return a base64-encoded ciphertext string."""
        if self._fernet is None:
            raise RuntimeError("EncryptionManager not initialized. Call initialize() first.")
        try:
            token = self._fernet.encrypt(plaintext.encode("utf-8"))
            return token.decode("utf-8")
        except Exception as exc:
            logger.error("Encryption failed: %s", exc)
            raise

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a base64-encoded ciphertext string and return the plaintext."""
        if self._fernet is None:
            raise RuntimeError("EncryptionManager not initialized. Call initialize() first.")
        try:
            plaintext = self._fernet.decrypt(ciphertext.encode("utf-8"))
            return plaintext.decode("utf-8")
        except Exception as exc:
            logger.error("Decryption failed: %s", exc)
            raise

    @property
    def is_initialized(self) -> bool:
        return self._fernet is not None
