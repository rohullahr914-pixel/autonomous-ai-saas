from __future__ import annotations

import uuid

from packages.core.security import (
    create_access_token,
    decode_token,
    generate_api_key,
    hash_api_key,
    hash_password,
    verify_api_key,
    verify_password,
)


def test_password_hash_round_trip() -> None:
    hashed = hash_password("CorrectHorseBatteryStaple1!")
    assert verify_password("CorrectHorseBatteryStaple1!", hashed)
    assert not verify_password("wrong-password", hashed)


def test_api_key_hash_round_trip() -> None:
    raw, prefix, last_four, stored_hash = generate_api_key()
    assert raw.startswith("ak_live_")
    assert prefix == raw[:12]
    assert last_four == raw[-4:]
    assert verify_api_key(raw, stored_hash)
    assert hash_api_key(raw) == stored_hash


def test_jwt_round_trip() -> None:
    user_id = uuid.uuid4()
    token = create_access_token(user_id, "admin")
    payload = decode_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["role"] == "admin"

