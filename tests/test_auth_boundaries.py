import hashlib
import hmac
import json
import time
import pytest
from fastapi import HTTPException
from app.auth import _b64url_encode, verify_token
from app.config import SECRET_KEY

def signed(payload, header=None):
    header = {"alg": "HS256", "typ": "JWT"} if header is None else header
    parts = [_b64url_encode(json.dumps(v).encode()) for v in (header, payload)]
    body = ".".join(parts)
    sig = hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest()
    return body + "." + _b64url_encode(sig)

def claims():
    return {"sub": "u1", "name": "Test User", "role": "analyst", "exp": int(time.time()) + 60}

@pytest.mark.parametrize("key,value", [
    ("sub", ""), ("name", None), ("role", "unknown"),
    ("exp", "9999999999"), ("exp", True), ("exp", 0),
])
def test_invalid_signed_claim(key, value):
    with pytest.raises(HTTPException) as exc:
        verify_token(signed({**claims(), key: value}))
    assert exc.value.status_code == 401

def test_wrong_header():
    with pytest.raises(HTTPException) as exc:
        verify_token(signed(claims(), {"alg": "none", "typ": "JWT"}))
    assert exc.value.status_code == 401

def test_expiry_boundary(monkeypatch):
    monkeypatch.setattr("app.auth.time.time", lambda: 100)
    with pytest.raises(HTTPException) as exc:
        verify_token(signed({**claims(), "exp": 100}))
    assert exc.value.status_code == 401

def test_non_object_payload():
    with pytest.raises(HTTPException) as exc:
        verify_token(signed([]))
    assert exc.value.status_code == 401
