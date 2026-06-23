import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend
import secrets

# ─── Encryption key ───────────────────────────────────────────────────────
# In production load from environment variable / secrets manager
# Never hardcode in source code
ENCRYPTION_KEY_HEX = os.getenv(
    "TRUSTNET_ENCRYPTION_KEY",
    secrets.token_hex(32)   # 32 bytes = 256 bits
)

# Convert hex key to bytes
try:
    ENCRYPTION_KEY = bytes.fromhex(ENCRYPTION_KEY_HEX)
except ValueError:
    ENCRYPTION_KEY = secrets.token_bytes(32)


# ─── AES-256-GCM Encryption ───────────────────────────────────────────────

def encrypt_file(data: bytes) -> bytes:
    """
    Encrypt file bytes using AES-256-GCM.
    Returns: nonce (12 bytes) + ciphertext
    AES-GCM provides both encryption and authentication.
    """
    aesgcm = AESGCM(ENCRYPTION_KEY)
    nonce  = secrets.token_bytes(12)   # 96-bit nonce for GCM
    ct     = aesgcm.encrypt(nonce, data, None)
    return nonce + ct                  # prepend nonce for decryption


def decrypt_file(encrypted_data: bytes) -> bytes:
    """
    Decrypt file bytes using AES-256-GCM.
    Expects: nonce (12 bytes) + ciphertext
    """
    aesgcm = AESGCM(ENCRYPTION_KEY)
    nonce  = encrypted_data[:12]
    ct     = encrypted_data[12:]
    return aesgcm.decrypt(nonce, ct, None)


def encrypt_field(value: str) -> str:
    """
    Encrypt a string field (PAN, Aadhaar etc) for database storage.
    Returns base64-encoded encrypted string.
    """
    if not value:
        return value
    encrypted = encrypt_file(value.encode("utf-8"))
    return base64.b64encode(encrypted).decode("utf-8")


def decrypt_field(encrypted_value: str) -> str:
    """Decrypt a base64-encoded encrypted field."""
    if not encrypted_value:
        return encrypted_value
    encrypted = base64.b64decode(encrypted_value.encode("utf-8"))
    return decrypt_file(encrypted).decode("utf-8")


def hash_identifier(value: str) -> str:
    """
    One-way hash for PAN, Aadhaar, device fingerprints.
    Used in fraud memory — we never store raw identifiers.
    SHA-256 with a pepper for added security.
    """
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.backends import default_backend
    import hashlib

    pepper = os.getenv("TRUSTNET_PEPPER", "trustnet-pepper-change-in-production")
    salted = f"{pepper}:{value}"
    return hashlib.sha256(salted.encode()).hexdigest()


# ─── Secure file storage ──────────────────────────────────────────────────

def save_encrypted_file(content: bytes, file_path: str) -> str:
    """
    Encrypt and save file to disk.
    Saves as .enc extension alongside original.
    Returns the encrypted file path.
    """
    encrypted     = encrypt_file(content)
    enc_path      = file_path + ".enc"
    with open(enc_path, "wb") as f:
        f.write(encrypted)
    return enc_path


def load_decrypted_file(enc_path: str) -> bytes:
    """Load and decrypt an encrypted file from disk."""
    with open(enc_path, "rb") as f:
        encrypted = f.read()
    return decrypt_file(encrypted)


def secure_delete(file_path: str):
    """
    Securely delete a file by overwriting with zeros first.
    Prevents recovery of sensitive document data.
    """
    try:
        if os.path.exists(file_path):
            size = os.path.getsize(file_path)
            with open(file_path, "wb") as f:
                f.write(b'\x00' * size)   # overwrite with zeros
            os.remove(file_path)
    except Exception:
        # If secure delete fails, try normal delete
        try:
            os.remove(file_path)
        except Exception:
            pass