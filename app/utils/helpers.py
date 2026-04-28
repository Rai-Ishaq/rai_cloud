import random
import string
import re
from datetime import datetime, timezone


def generate_rai_id() -> str:
    """Generate unique RAI-XXXXX ID."""
    suffix = "".join(random.choices(string.digits, k=5))
    return f"RAI-{suffix}"


def generate_otp(length: int = 6) -> str:
    return "".join(random.choices(string.digits, k=length))


def generate_token(length: int = 32) -> str:
    return "".join(random.choices(string.ascii_letters + string.digits, k=length))


def normalize_phone(phone: str) -> str:
    """Normalize phone to E.164 format without + sign for WhatsApp (e.g. 923001234567)."""
    phone = re.sub(r"[^\d+]", "", phone)
    if phone.startswith("+"):
        return phone[1:]
    if phone.startswith("0"):
        return "92" + phone[1:]
    return phone


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def paginate(query_result: list, page: int, per_page: int) -> tuple[list, int]:
    total = len(query_result)
    start = (page - 1) * per_page
    end = start + per_page
    return query_result[start:end], total
