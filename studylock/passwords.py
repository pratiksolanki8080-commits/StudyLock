"""Local emergency password verifiers. Existing interrupted sessions use SHA-256."""
import hashlib
import hmac
import secrets


def create(password: str) -> str:
    if not 6 <= len(password) <= 128 or not password.strip():
        raise ValueError("Use 6–128 characters for your exit password.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return "pbkdf2-v1:" + (salt + digest).hex()


def matches(password: str, record: str) -> bool:
    if not isinstance(record, str):
        return False
    if len(record) == 64 and record.isascii():
        return hmac.compare_digest(hashlib.sha256(password.encode()).hexdigest(), record)
    if not record.startswith("pbkdf2-v1:") or len(password) > 128:
        return False
    try:
        raw = bytes.fromhex(record.split(":", 1)[1])
    except ValueError:
        return False
    return len(raw) == 48 and hmac.compare_digest(
        hashlib.pbkdf2_hmac("sha256", password.encode(), raw[:16], 600_000), raw[16:])
