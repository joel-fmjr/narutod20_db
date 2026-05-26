"""
Test settings: override database and cache to use in-memory backends.
This allows running tests locally without Docker.

Usage:
    DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test python manage.py test ...
"""

from naruto_techniques.settings import *  # noqa: F401, F403

# Use SQLite in-memory for fast, Docker-free test runs
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# Use in-memory dummy cache to avoid Redis dependency during tests
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.dummy.DummyCache',
    }
}

# Disable the cache_page decorator side-effects in tests
# (DummyCache simply doesn't cache anything, which is fine for tests)

# Speed up password hashing during tests
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

# Silence logging noise in tests
LOGGING = {
    'version': 1,
    'disable_existing_loggers': True,
    'handlers': {
        'null': {'class': 'logging.NullHandler'},
    },
    'root': {
        'handlers': ['null'],
    },
}
