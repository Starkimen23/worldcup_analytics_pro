from scripts.migrate_beta_users_to_supabase import BETA_ACCESS_EXPIRES_AT, build_app_user_payload


def test_build_app_user_payload_hashes_plain_password() -> None:
    payload = build_app_user_payload(
        {
            "username": "Beta1",
            "email": "Beta1@Example.com",
            "password": "correct-password",
            "display_name": "Usuario Beta 1",
            "role": "beta",
        }
    )

    assert payload["username"] == "beta1"
    assert payload["email"] == "beta1@example.com"
    assert payload["plan"] == "pro"
    assert payload["plan_status"] == "active"
    assert payload["access_expires_at"] == BETA_ACCESS_EXPIRES_AT
    assert payload["password_hash"].startswith("$2")
    assert "password" not in payload


def test_build_app_user_payload_preserves_existing_hash_without_plain_password() -> None:
    payload = build_app_user_payload(
        {
            "username": "beta2",
            "password_hash": "pbkdf2_sha256$260000$salt$digest",
            "display_name": "Usuario Beta 2",
            "role": "beta",
        }
    )

    assert payload["password_hash"] == "pbkdf2_sha256$260000$salt$digest"
    assert "password" not in payload

