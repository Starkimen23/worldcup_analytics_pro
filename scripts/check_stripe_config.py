"""Check Stripe billing configuration without printing secrets."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:  # noqa: E402
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

from backend.billing.repository import is_billing_enabled  # noqa: E402
from backend.services.stripe_service import (  # noqa: E402
    PRICE_ENV_CANDIDATES,
    get_app_base_url,
    get_configured_price_env_name,
    get_world_cup_pass_price_id,
)


def main() -> None:
    if load_dotenv:
        load_dotenv(PROJECT_ROOT / ".env", override=False)

    billing_enabled = is_billing_enabled()
    secret_present = bool(os.getenv("STRIPE_SECRET_KEY", "").strip())
    webhook_present = bool(os.getenv("STRIPE_WEBHOOK_SECRET", "").strip())
    price_env_name = get_configured_price_env_name()
    price_present = bool(price_env_name)

    print("Stripe billing config")
    print(f"billing_enabled: {billing_enabled}")
    print(f"stripe_secret_key_present: {secret_present}")
    print(f"stripe_webhook_secret_present: {webhook_present}")
    print(f"price_env_name: {price_env_name or 'missing'}")
    print(f"accepted_price_env_names: {', '.join(PRICE_ENV_CANDIDATES)}")
    print(f"app_base_url_configured_or_default: {get_app_base_url()}")

    if billing_enabled and not webhook_present:
        print("warning: STRIPE_WEBHOOK_SECRET is required when BILLING_ENABLED=true")
    if not secret_present or not price_present:
        print("price_lookup: skipped_missing_config")
        return

    try:
        import stripe

        stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "").strip()
        price = stripe.Price.retrieve(get_world_cup_pass_price_id(), expand=["product"])
        product = price.get("product") if isinstance(price, dict) else getattr(price, "product", None)
        product_id = product.get("id") if isinstance(product, dict) else getattr(product, "id", product)
        print("price_lookup: ok")
        print(f"price_id_present: {bool(getattr(price, 'id', None) or (price.get('id') if isinstance(price, dict) else None))}")
        print(f"product_id: {product_id or 'unknown'}")
    except Exception as exc:
        print(f"price_lookup: failed ({exc.__class__.__name__})")


if __name__ == "__main__":
    main()

