import logging
import os
import sys
from pathlib import Path
from decouple import config, Csv

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('SECRET_KEY', default='django-insecure-rodz-tutoring-dev-key-change-in-production')
DEBUG = config('DEBUG', default=True, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='127.0.0.1,localhost,0.0.0.0,testserver', cast=Csv())

# Proxy, CSRF & Cookie Security Settings
# Trust X-Forwarded-Proto from reverse proxies (Nginx, Caddy, Cloudflare, AWS ALB)
# so Django recognizes HTTPS requests and validates Origin headers accurately.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = config('USE_X_FORWARDED_HOST', default=False, cast=bool)


def _normalize_csrf_origin(entry):
    """Ensure a CSRF_TRUSTED_ORIGINS entry includes an explicit scheme."""
    value = entry.strip().rstrip('/')
    if not value or value == '*':
        return []
    if value.startswith(('http://', 'https://')):
        return [value]
    if value.startswith('.'):
        bare = value.lstrip('.')
        return [
            f'https://*{value}',
            f'http://*{value}',
            f'https://{bare}',
            f'http://{bare}',
        ]
    return [f'https://{value}', f'http://{value}']


_default_trusted_origins = [
    'https://rodztutoring.co.za',
    'https://www.rodztutoring.co.za',
    'https://*.rodztutoring.co.za',
    'http://rodztutoring.co.za',
    'http://www.rodztutoring.co.za',
    'http://localhost:8000',
    'http://127.0.0.1:8000',
    'http://localhost:8089',
    'http://127.0.0.1:8089',
]

_raw_csrf_origins = config('CSRF_TRUSTED_ORIGINS', default='', cast=Csv())
_computed_csrf_origins = []

for _origin in _raw_csrf_origins:
    _computed_csrf_origins.extend(_normalize_csrf_origin(_origin))

for _host in ALLOWED_HOSTS:
    if _host in ('*', 'testserver', '0.0.0.0'):
        continue
    _computed_csrf_origins.extend(_normalize_csrf_origin(_host))

_computed_csrf_origins.extend(_default_trusted_origins)
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(_computed_csrf_origins))

# Cookie settings (SECURE flags are env-configurable so direct HTTP IP access still works)
CSRF_COOKIE_SECURE = config('CSRF_COOKIE_SECURE', default=False, cast=bool)
SESSION_COOKIE_SECURE = config('SESSION_COOKIE_SECURE', default=False, cast=bool)
CSRF_COOKIE_SAMESITE = config('CSRF_COOKIE_SAMESITE', default='Lax')
SESSION_COOKIE_SAMESITE = config('SESSION_COOKIE_SAMESITE', default='Lax')
CSRF_COOKIE_HTTPONLY = False

# Branded CSRF failure view (replaces Django's default plain-text 403 page)
CSRF_FAILURE_VIEW = 'rodz_project.views.csrf_failure_view'

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'whitenoise.runserver_nostatic',
    'django.contrib.staticfiles',

    # Custom Core Apps
    'accounts.apps.AccountsConfig',
    'content_hub.apps.ContentHubConfig',
    'wallet.apps.WalletConfig',
    'quizzes.apps.QuizzesConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.middleware.gzip.GZipMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'rodz_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.brand_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'rodz_project.wsgi.application'

DATABASE_URL = config('DATABASE_URL', default='').strip()
POSTGRES_DB = config('POSTGRES_DB', default='').strip()
DB_CONN_MAX_AGE = config('DB_CONN_MAX_AGE', default=60, cast=int)
DB_SSL_REQUIRE = config('DB_SSL_REQUIRE', default=False, cast=bool)

if DATABASE_URL:
    import dj_database_url

    DATABASES = {
        'default': dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=DB_CONN_MAX_AGE,
            conn_health_checks=True,
            ssl_require=DB_SSL_REQUIRE,
        )
    }
    DATABASES['default'].setdefault('OPTIONS', {})
    DATABASES['default']['OPTIONS'].setdefault('connect_timeout', 10)
elif POSTGRES_DB:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': POSTGRES_DB,
            'USER': config('POSTGRES_USER', default='rodz'),
            'PASSWORD': config('POSTGRES_PASSWORD', default=''),
            'HOST': config('POSTGRES_HOST', default='db'),
            'PORT': config('POSTGRES_PORT', default='5432'),
            'CONN_MAX_AGE': DB_CONN_MAX_AGE,
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {
                'connect_timeout': 10,
                **({'sslmode': 'require'} if DB_SSL_REQUIRE else {}),
            },
        }
    }
else:
    DB_DIR = config('DB_DIR', default=None)
    if DB_DIR:
        DB_PATH = Path(DB_DIR) / 'db.sqlite3'
    else:
        DB_PATH = Path(config('SQLITE_PATH', default=str(BASE_DIR / 'db.sqlite3')))

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': DB_PATH,
            'CONN_MAX_AGE': DB_CONN_MAX_AGE,
            'OPTIONS': {
                'timeout': 20,
            },
        }
    }

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'rodz-tutoring-cache',
        'TIMEOUT': 300,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 6},
    },
]

# Custom User Model
AUTH_USER_MODEL = 'accounts.CustomUser'

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Johannesburg'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}
WHITENOISE_MAX_AGE = 0 if DEBUG else 300

# Media Files (User uploads & Protected PDFs)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:dashboard'
LOGOUT_REDIRECT_URL = 'home'

# WhatsApp & Business details
WHATSAPP_PHONE = config('WHATSAPP_PHONE', default='27745685212')
WHATSAPP_DISPLAY_PHONE = config('WHATSAPP_DISPLAY_PHONE', default='+27 74 568 5212')
INFO_EMAIL = config('INFO_EMAIL', default='info@rodztutoring.co.za')

# Email & SMTP Configuration (Loaded from .env, managed dynamically by Admin)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
_smtp_configured = bool(EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='django.core.mail.backends.smtp.EmailBackend' if _smtp_configured else 'django.core.mail.backends.console.EmailBackend'
)
EMAIL_HOST = config('EMAIL_HOST', default='smtp-relay.brevo.com')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_USE_SSL = config('EMAIL_USE_SSL', default=False, cast=bool)
EMAIL_TIMEOUT = config('EMAIL_TIMEOUT', default=15, cast=int)
SYSTEM_EMAIL = config('SYSTEM_EMAIL', default='info@rodztutoring.co.za')
DEFAULT_FROM_EMAIL = SYSTEM_EMAIL
NOTIFICATION_EMAIL = config('NOTIFICATION_EMAIL', default='admin@rodztutoring.co.za')
CONTACT_FORM_RECIPIENT_EMAIL = config('CONTACT_FORM_RECIPIENT_EMAIL', default='rodstutoring@gmail.com')

# ------------------------------------------------------------------------------
# Sentry Error Monitoring
# Must strictly run ONLY in production (DEBUG=False) when SENTRY_DSN / SENTRY_KEY is present
# Pattern aligned with clarity-retail-lan
# ------------------------------------------------------------------------------
def _resolve_sentry_release():
    explicit = config('SENTRY_RELEASE', default='').strip()
    if explicit:
        return explicit
    version_file = BASE_DIR / 'version.txt'
    app_version = ''
    if version_file.exists():
        app_version = version_file.read_text(encoding='utf-8').strip()
    build_hash = os.environ.get('APP_BUILD_HASH', '').strip()
    if app_version:
        if build_hash and build_hash != 'unknown':
            return f'rodz-tutoring@{app_version}+{build_hash[:7]}'
        return f'rodz-tutoring@{app_version}'
    if build_hash and build_hash != 'unknown':
        return f'rodz-tutoring@{build_hash[:7]}'
    return 'rodz-tutoring@dev'


SENTRY_DSN = config(
    'SENTRY_DSN',
    default=config('SENTRY_KEY', default=os.getenv('SENTRY_DSN', os.getenv('SENTRY_KEY', ''))),
).strip()
SENTRY_KEY = SENTRY_DSN
SENTRY_BROWSER_DSN = config('SENTRY_BROWSER_DSN', default=os.getenv('SENTRY_BROWSER_DSN', '')).strip()
SENTRY_ENVIRONMENT = os.getenv('SENTRY_ENVIRONMENT', config('SENTRY_ENVIRONMENT', default='production')).strip()
SENTRY_RELEASE = _resolve_sentry_release()
SENTRY_TRACES_SAMPLE_RATE = float(
    os.getenv('SENTRY_TRACES_RATE', config('SENTRY_TRACES_SAMPLE_RATE', default=0.1, cast=float))
)
SENTRY_PROFILES_SAMPLE_RATE = float(
    os.getenv('SENTRY_PROFILES_RATE', config('SENTRY_PROFILES_SAMPLE_RATE', default=0.05, cast=float))
)
SENTRY_REPLAYS_SESSION_SAMPLE_RATE = float(
    os.getenv('SENTRY_REPLAYS_SESSION_RATE', config('SENTRY_REPLAYS_SESSION_SAMPLE_RATE', default=0.1, cast=float))
)
SENTRY_REPLAYS_ON_ERROR_SAMPLE_RATE = float(
    os.getenv('SENTRY_REPLAYS_ON_ERROR_RATE', config('SENTRY_REPLAYS_ON_ERROR_SAMPLE_RATE', default=1.0, cast=float))
)


def init_sentry():
    """Initializes Sentry SDK if not already initialized, strictly in production with a valid key."""
    dsn = config(
        'SENTRY_DSN',
        default=config('SENTRY_KEY', default=os.getenv('SENTRY_DSN', os.getenv('SENTRY_KEY', ''))),
    ).strip()
    if not dsn:
        return
    try:
        import sentry_sdk
        from sentry_sdk.integrations.django import DjangoIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration

        if sentry_sdk.is_initialized():
            return

        traces_rate = float(
            os.getenv('SENTRY_TRACES_RATE', config('SENTRY_TRACES_SAMPLE_RATE', default=0.1, cast=float))
        )
        profiles_rate = float(
            os.getenv('SENTRY_PROFILES_RATE', config('SENTRY_PROFILES_SAMPLE_RATE', default=0.05, cast=float))
        )

        sentry_sdk.init(
            dsn=dsn,
            environment=os.getenv('SENTRY_ENVIRONMENT', config('SENTRY_ENVIRONMENT', default='production')),
            release=SENTRY_RELEASE,
            data_collection={
                'user_info': True,
            },
            traces_sample_rate=traces_rate,
            profile_session_sample_rate=profiles_rate,
            profile_lifecycle='trace',
            integrations=[
                DjangoIntegration(),
                LoggingIntegration(
                    level=logging.INFO,
                    breadcrumb_level=logging.INFO,
                    event_level=logging.ERROR,
                ),
            ],
        )
    except Exception:
        pass


_running_tests = 'test' in sys.argv
if not DEBUG and SENTRY_DSN and not _running_tests:
    init_sentry()

