"""
Authentication module for Password Manager.
Master password is hashed with PBKDF2-HMAC-SHA256 (via hashlib) before storage.
The raw master password is NEVER written to disk.
"""

import hashlib
import hmac
import os
import logging

logger = logging.getLogger(__name__)

# PBKDF2 parameters
HASH_ALGORITHM = "sha256"
ITERATIONS = 390_000
KEY_LENGTH = 32      # bytes
SALT_LENGTH = 32     # bytes


def hash_master_password(master_password: str) -> str:
    """
    Hash the master password using PBKDF2-HMAC-SHA256.
    Returns a colon-separated string:  <hex_salt>:<hex_hash>
    """
    salt = os.urandom(SALT_LENGTH)
    key = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM,
        master_password.encode("utf-8"),
        salt,
        ITERATIONS,
        dklen=KEY_LENGTH,
    )
    return f"{salt.hex()}:{key.hex()}"


def verify_master_password(master_password: str, stored_hash: str) -> bool:
    """
    Verify the master password against the stored PBKDF2 hash.
    Uses hmac.compare_digest to prevent timing attacks.
    """
    try:
        salt_hex, key_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected_key = bytes.fromhex(key_hex)
        candidate_key = hashlib.pbkdf2_hmac(
            HASH_ALGORITHM,
            master_password.encode("utf-8"),
            salt,
            ITERATIONS,
            dklen=KEY_LENGTH,
        )
        return hmac.compare_digest(candidate_key, expected_key)
    except Exception as exc:
        logger.error("Password verification error: %s", exc)
        return False
