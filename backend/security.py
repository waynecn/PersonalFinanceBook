import hashlib
import hmac
import re
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
YEAR_RE = re.compile(r"^\d{4}$")
MAX_CENTS = 999_999_999
NAME_MAX = 30


def validate_username(value) -> str:
    if not isinstance(value, str) or not USERNAME_RE.match(value):
        raise ValueError("用户名需为 3–32 位字母、数字或下划线")
    return value


def validate_password(value) -> str:
    if not isinstance(value, str) or len(value) < 8:
        raise ValueError("密码长度至少 8 位")
    if len(value) > 128:
        raise ValueError("密码过长")
    return value


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, hash_hex = stored.split("$")
        dk = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1, dklen=32
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(dk.hex(), hash_hex)


def parse_amount(value) -> int:
    if isinstance(value, bool) or value is None:
        raise ValueError("金额格式不正确")
    try:
        amount = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError("金额格式不正确")
    if not amount.is_finite():
        raise ValueError("金额格式不正确")
    if amount != amount.quantize(Decimal("0.01")):
        raise ValueError("金额最多两位小数")
    cents = int(amount * 100)
    if cents <= 0:
        raise ValueError("金额必须大于 0")
    if cents > MAX_CENTS:
        raise ValueError("金额超过上限 9,999,999.99")
    return cents


def validate_date(value) -> str:
    if not isinstance(value, str) or not DATE_RE.match(value):
        raise ValueError("日期格式应为 YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError("日期不存在")
    return value


def validate_name(value) -> str:
    if not isinstance(value, str):
        raise ValueError("名称不能为空")
    name = value.strip()
    if not name:
        raise ValueError("名称不能为空")
    if len(name) > NAME_MAX:
        raise ValueError(f"名称不能超过 {NAME_MAX} 个字符")
    return name


def validate_text(value, max_len: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("文本格式不正确")
    text = value.strip()
    if len(text) > max_len:
        raise ValueError(f"文本不能超过 {max_len} 个字符")
    return text
