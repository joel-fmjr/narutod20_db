"""
Test settings: override database to use an in-memory backend.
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

# The manifest storage needs collectstatic, which only runs on deployment
STORAGES = {
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
    },
}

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
