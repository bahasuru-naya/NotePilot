from app.core.security import decrypt_secret, encrypt_secret, mask_secret


def test_aes_256_gcm_encryption_round_trip_and_masking():
    raw_key = "gsk_example_secret_key_9876543210"
    ciphertext, nonce, masked = encrypt_secret(raw_key)

    assert ciphertext != raw_key.encode("utf-8")
    assert len(nonce) == 12
    assert masked == "gsk_••••3210"
    assert raw_key not in masked

    decrypted = decrypt_secret(ciphertext, nonce)
    assert decrypted == raw_key
    assert mask_secret("short") == "••••••••"
