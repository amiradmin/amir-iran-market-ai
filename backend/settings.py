from __future__ import annotations

import os

from django.core.management.utils import get_random_secret_key

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY") or get_random_secret_key()
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", "backend"]
INSTALLED_APPS = ["backend", "backend.intraday"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ROOT_URLCONF = "backend.urls"
WSGI_APPLICATION = "backend.wsgi.application"
MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
APPEND_SLASH = False

TIME_ZONE = "UTC"
USE_TZ = True

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.getenv("PGHOST", "localhost"),
        "PORT": os.getenv("PGPORT", "5432"),
        "NAME": os.getenv("PGDATABASE", "market"),
        "USER": os.getenv("PGUSER", "market"),
        "PASSWORD": os.getenv("PGPASSWORD", ""),
        "OPTIONS": {
            "connect_timeout": 3,
            "sslmode": os.getenv("PGSSLMODE", "prefer"),
            "options": "-c statement_timeout=1500",
        },
    },
}
