import os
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
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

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
EMAIL_BACKEND = config(
    'EMAIL_BACKEND', 
    default='django.core.mail.backends.smtp.EmailBackend' if EMAIL_HOST_USER else 'django.core.mail.backends.console.EmailBackend'
)
EMAIL_HOST = config('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_USE_SSL = config('EMAIL_USE_SSL', default=False, cast=bool)
SYSTEM_EMAIL = config('SYSTEM_EMAIL', default='info@rodztutoring.co.za')
DEFAULT_FROM_EMAIL = SYSTEM_EMAIL
NOTIFICATION_EMAIL = config('NOTIFICATION_EMAIL', default='admin@rodztutoring.co.za')

