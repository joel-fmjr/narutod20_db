"""
Profiling settings: development settings plus Silk and Zeal.

Uses its own database, so Silk's tables never reach the development one.
See "Profiling" in README.md. Never use these settings in production.
"""

from decouple import config

from naruto_techniques.settings import *  # noqa: F401, F403
from naruto_techniques.settings import DATABASES, INSTALLED_APPS, MIDDLEWARE

DATABASES['default']['NAME'] = config(
    'PROFILE_POSTGRES_DB', default='naruto_profile'
)

# The benchmark turns the tools off so they do not inflate its timings.
if config('PROFILE_TOOLS', default=True, cast=bool):
    INSTALLED_APPS += ['silk', 'zeal']
    MIDDLEWARE.insert(0, 'silk.middleware.SilkyMiddleware')
    MIDDLEWARE.append('zeal.middleware.zeal_middleware')
    ROOT_URLCONF = 'naruto_techniques.urls_profile'

# Log N+1 queries instead of failing the request.
ZEAL_RAISE = False
ZEAL_SHOW_ALL_CALLERS = True
SILKY_IGNORE_PATHS = ['/favicon.ico']
SILKY_MAX_RECORDED_REQUESTS = 1000
