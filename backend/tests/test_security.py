from app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    mask_api_key,
    verify_password,
)


def test_hash_and_verify_password():
    hashed = hash_password("secret123")
    assert hashed != "secret123"
    assert verify_password("secret123", hashed)
    assert not verify_password("wrong", hashed)


def test_verify_password_handles_none_hash():
    assert verify_password("x", None) is False


def test_access_token_roundtrip():
    assert decode_access_token(create_access_token(42)) == 42


def test_decode_invalid_token_returns_none():
    assert decode_access_token("not-a-token") is None


def test_mask_api_key():
    assert mask_api_key("sk-abcdefgh1234") == "sk-****1234"
    assert mask_api_key(None) is None
