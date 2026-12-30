import os

from django.core.management.utils import get_random_secret_key

os.environ.setdefault("SECRET_KEY", get_random_secret_key())
os.environ.setdefault("PAYMENT_WEBHOOK_SECRET", "test-webhook-secret")

from config.settings import *  # noqa: F403, E402
