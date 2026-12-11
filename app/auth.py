import base64
import hashlib
import hmac
import json
import time
from fastapi import HTTPException
from app.config import SECRET_KEY, TOKEN_TTL_SECONDS, DEMO_USERS


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("utf-8")


def _b64url_decode(value: str) -> bytes:
    pad = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + pad).encode("utf-8"))


def mint_token(user_id: str, name: str, role: str, ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "name": name,
        "role": role,
        "exp": int(time.time()) + ttl_seconds,
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


def verify_token(token: str) -> dict:
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Malformed bearer token") from exc

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(_b64url_encode(expected_sig), signature_b64):
        raise HTTPException(status_code=401, detail="Invalid bearer token")

    try:
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(payload_b64))
        if header != {"alg": "HS256", "typ": "JWT"} or not isinstance(payload, dict):
            raise ValueError("Invalid token structure")
        if any(not isinstance(payload.get(k), str) or not payload[k].strip()
               for k in ("sub", "name", "role")):
            raise ValueError("Invalid identity claims")
        if payload["role"] not in DEMO_USERS or type(payload.get("exp")) is not int:
            raise ValueError("Invalid role or expiry")
    except (ValueError, TypeError, UnicodeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid bearer token claims") from exc
    if payload["exp"] <= int(time.time()):
        raise HTTPException(status_code=401, detail="Expired bearer token")
    return payload
