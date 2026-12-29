"""
core/passwords.py
-----------------
Password handling for EV accounts. Passwords are never stored: only a salted scrypt hash (memory-hard, so
guessing is slow and expensive) with its settings kept inside the hash string, so the cost can be raised later
and old hashes still verify. Falls back to PBKDF2 only if this Python has no scrypt.

Also: the password rules, a strength meter for the sign-up screen, and one-time recovery codes.

Standard library only.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import unicodedata

# scrypt: N=2**16 uses about 64 MB and roughly a fifth of a second on a laptop.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 16, 8, 1
PBKDF2_ITERATIONS = 600_000
MIN_LEN, MAX_LEN = 8, 128
_MAXMEM = 256 * 1024 * 1024

_COMMON = frozenset("""
password password1 password123 passw0rd p@ssword p@ssw0rd 12345678 123456789 1234567890 qwertyui qwerty123 qwertyuiop
iloveyou admin123 welcome1 welcome123 letmein1 letmein123 abc12345 abcd1234 monkey123 dragon123 football1 baseball1
sunshine1 princess1 superman1 batman123 ironman123 spiderman1 11111111 00000000 123123123 1q2w3e4r 1qaz2wsx
evaiassistant evai1234 jarvis123 password! changeme1 test1234 gmail1234 google123 india123 india@123
""".split())


def _norm(password: str) -> bytes:
    """The same password typed with a different keyboard layout of Unicode must hash the same."""
    return unicodedata.normalize("NFKC", password).encode("utf-8")


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def hash_password(password: str, n: int | None = None) -> str:
    salt = secrets.token_bytes(16)
    if hasattr(hashlib, "scrypt"):
        n = n or SCRYPT_N
        digest = hashlib.scrypt(_norm(password), salt=salt, n=n, r=SCRYPT_R, p=SCRYPT_P, maxmem=_MAXMEM, dklen=32)
        return f"scrypt${n}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(digest)}"
    digest = hashlib.pbkdf2_hmac("sha256", _norm(password), salt, PBKDF2_ITERATIONS, 32)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    """True when `password` matches the stored hash. Never raises: a damaged hash simply doesn't match."""
    try:
        parts = (stored or "").split("$")
        if parts[0] == "scrypt" and len(parts) == 6 and hasattr(hashlib, "scrypt"):
            n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
            salt, want = base64.b64decode(parts[4]), base64.b64decode(parts[5])
            got = hashlib.scrypt(_norm(password), salt=salt, n=n, r=r, p=p, maxmem=_MAXMEM, dklen=len(want))
            return hmac.compare_digest(got, want)
        if parts[0] == "pbkdf2_sha256" and len(parts) == 4:
            salt, want = base64.b64decode(parts[2]), base64.b64decode(parts[3])
            got = hashlib.pbkdf2_hmac("sha256", _norm(password), salt, int(parts[1]), len(want))
            return hmac.compare_digest(got, want)
    except (ValueError, TypeError, MemoryError):
        pass
    return False


def needs_rehash(stored: str) -> bool:
    """True when the hash was made with weaker settings than today's (so it is upgraded after a good login)."""
    parts = (stored or "").split("$")
    if parts[0] == "scrypt" and len(parts) == 6:
        try:
            return int(parts[1]) < SCRYPT_N or int(parts[2]) < SCRYPT_R
        except ValueError:
            return True
    return hasattr(hashlib, "scrypt")


_DUMMY = None


def dummy_verify(password: str) -> None:
    """Does the same work as a real check, so 'no such account' takes as long as 'wrong password'."""
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = hash_password("evai-timing-equaliser")
    verify_password(password, _DUMMY)


# ------------------------------------------------------------------ rules and meter
def _classes(pw: str) -> int:
    return sum((any(c.islower() for c in pw), any(c.isupper() for c in pw),
                any(c.isdigit() for c in pw), any(not c.isalnum() for c in pw)))


def check_policy(password: str, email: str = "", name: str = "") -> str | None:
    """None when the password is acceptable, otherwise one plain sentence saying what to fix."""
    pw = password or ""
    if len(pw) < MIN_LEN:
        return f"Use at least {MIN_LEN} characters."
    if len(pw) > MAX_LEN:
        return f"Use at most {MAX_LEN} characters."
    if pw != pw.strip():
        return "Remove the spaces at the start or end."
    if any(ord(c) < 32 for c in pw):
        return "That password has a character that can't be used."
    if _classes(pw) < 2:
        return "Mix at least two kinds of characters: letters, numbers or symbols."
    low = pw.lower()
    if low in _COMMON or len(set(low)) <= 2:
        return "That password is too easy to guess. Pick something less common."
    local = (email or "").split("@")[0].lower().replace(".", "")
    if len(local) >= 4 and local in low.replace(".", ""):
        return "Your password shouldn't contain your Gmail name."
    for part in (name or "").lower().split():
        if len(part) >= 4 and part in low:
            return "Your password shouldn't contain your name."
    return None


def strength(password: str) -> tuple[int, str]:
    """(0-4, label) for the meter under the password box."""
    pw = password or ""
    if not pw:
        return 0, ""
    score = 0
    if len(pw) >= 8:
        score += 1
    if len(pw) >= 12:
        score += 1
    if _classes(pw) >= 3:
        score += 1
    if len(pw) >= 16 and _classes(pw) >= 2:
        score += 1
    if pw.lower() in _COMMON or len(pw) < 6 or len(set(pw.lower())) <= 3:
        score = 0
    score = max(0, min(4, score))
    return score, ("Too weak", "Weak", "Okay", "Strong", "Excellent")[score]


# ------------------------------------------------------------------ recovery codes
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # no 0/O or 1/I to mix up when typing from paper
CODE_GROUPS, CODE_GROUP_LEN = 4, 4


def new_recovery_code() -> str:
    raw = "".join(secrets.choice(_ALPHABET) for _ in range(CODE_GROUPS * CODE_GROUP_LEN))
    return "-".join(raw[i:i + CODE_GROUP_LEN] for i in range(0, len(raw), CODE_GROUP_LEN))


def clean_code(code: str) -> str:
    """What was typed, as the bare 16 characters (case, dashes and spaces don't matter), or '' if it can't be a code."""
    raw = "".join(c for c in (code or "").upper() if c.isalnum())
    return raw if len(raw) == CODE_GROUPS * CODE_GROUP_LEN and all(c in _ALPHABET for c in raw) else ""


def code_prefix(code: str) -> str:
    return clean_code(code)[:CODE_GROUP_LEN]


def hash_code(code: str) -> str:
    # a recovery code has 80 random bits, so a lighter (faster) scrypt setting is just as safe as for a password
    return hash_password(clean_code(code), n=min(2 ** 14, SCRYPT_N))


def verify_code(code: str, stored: str) -> bool:
    c = clean_code(code)
    return bool(c) and verify_password(c, stored)
