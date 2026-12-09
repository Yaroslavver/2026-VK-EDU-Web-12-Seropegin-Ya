"""Django settings for DevHelp (VK EDU Web)."""
import os
import sys
from ipaddress import IPv4Address
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# В Docker переменные .env.docker передаёт Compose и они имеют приоритет.
load_dotenv(BASE_DIR / '.env.local')


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


def docker_gateway():
    routes = Path('/proc/net/route')
    if routes.is_file():
        for route in routes.read_text().splitlines()[1:]:
            _, destination, gateway, *_ = route.split()
            if destination == '00000000':
                return str(IPv4Address(int(gateway, 16).to_bytes(4, 'little')))


SECRET_KEY = os.environ['SECRET_KEY']

DEBUG = env_bool('DEBUG')

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
    'questions',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'application.urls'

TESTING = sys.argv[1:2] == ['test']
DEBUG_TOOLBAR_ENABLED = DEBUG and not TESTING

if DEBUG_TOOLBAR_ENABLED:
    INSTALLED_APPS += ['debug_toolbar']
    MIDDLEWARE.insert(1, 'debug_toolbar.middleware.DebugToolbarMiddleware')
    INTERNAL_IPS = env_list('INTERNAL_IPS', '127.0.0.1,::1')
    if env_bool('RUNNING_IN_DOCKER') and (gateway := docker_gateway()):
        INTERNAL_IPS.append(gateway)

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.sidebar',
            ],
        },
    },
]

WSGI_APPLICATION = 'application.wsgi.application'


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('POSTGRES_DB', 'devhelp'),
        'USER': os.getenv('POSTGRES_USER', 'devhelp'),
        'PASSWORD': os.getenv('POSTGRES_PASSWORD', ''),
        'HOST': os.getenv('DB_HOST', '127.0.0.1'),
        'PORT': os.getenv('DB_PORT', '5432'),
    }
}

REDIS_HOST = os.getenv('REDIS_HOST', '127.0.0.1')
REDIS_PORT = int(os.getenv('REDIS_PORT', '6379'))
REDIS_CACHE_DB = int(os.getenv('REDIS_CACHE_DB', '0'))
REDIS_BROKER_DB = int(os.getenv('REDIS_BROKER_DB', '1'))
REDIS_BEAT_DB = int(os.getenv('REDIS_BEAT_DB', '2'))
if len({REDIS_CACHE_DB, REDIS_BROKER_DB, REDIS_BEAT_DB}) != 3:
    raise ImproperlyConfigured('Redis cache, broker and Beat must use different databases.')
REDIS_ENDPOINT = f'redis://{REDIS_HOST}:{REDIS_PORT}'

CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': f'{REDIS_ENDPOINT}/{REDIS_CACHE_DB}',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'IGNORE_EXCEPTIONS': True,
            'SOCKET_CONNECT_TIMEOUT': 2,
            'SOCKET_TIMEOUT': 2,
        },
        'TIMEOUT': int(os.getenv('SIDEBAR_CACHE_TIMEOUT', '600')),
    },
}
if TESTING:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}

CELERY_BROKER_URL = f'{REDIS_ENDPOINT}/{REDIS_BROKER_DB}'
CELERY_RESULT_BACKEND = f'{REDIS_ENDPOINT}/{REDIS_BEAT_DB}'
CELERY_BEAT_SCHEDULER = 'redbeat.RedBeatScheduler'
CELERY_REDBEAT_REDIS_URL = f'{REDIS_ENDPOINT}/{REDIS_BEAT_DB}'
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_TRANSPORT_OPTIONS = {
    'socket_connect_timeout': 2,
    'socket_timeout': 2,
    'retry_on_timeout': False,
    'max_retries': 2,
}
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_PUBLISH_RETRY_POLICY = {'max_retries': 2, 'interval_start': 0, 'interval_step': 0.2}
SIDEBAR_REFRESH_INTERVAL = int(os.getenv('SIDEBAR_REFRESH_INTERVAL', '300'))
CELERY_BEAT_SCHEDULE = {
    'popular-tags': {'task': 'core.tasks.refresh_popular_tags', 'schedule': SIDEBAR_REFRESH_INTERVAL},
    'best-members': {'task': 'core.tasks.refresh_best_members', 'schedule': SIDEBAR_REFRESH_INTERVAL},
}

SITE_URL = os.getenv('SITE_URL', 'http://127.0.0.1:8000').rstrip('/')
CENTRIFUGO_API_URL = os.getenv('CENTRIFUGO_API_URL', 'http://127.0.0.1:9000/api/publish')
CENTRIFUGO_WS_URL = os.getenv('CENTRIFUGO_WS_URL', 'ws://127.0.0.1:8001/connection/websocket')
CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY = os.getenv('CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY', '')
CENTRIFUGO_HTTP_API_KEY = os.getenv('CENTRIFUGO_HTTP_API_KEY', '')

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST', '127.0.0.1')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '1025'))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS')
EMAIL_TIMEOUT = 5
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'DevHelp <notifications@devhelp.example>')


AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LOGIN_URL = 'core:login'
LOGIN_REDIRECT_URL = 'questions:index'
LOGOUT_REDIRECT_URL = 'questions:index'
CSRF_FAILURE_VIEW = 'core.views.csrf_failure'


LANGUAGE_CODE = 'ru-ru'

TIME_ZONE = 'Europe/Moscow'

USE_I18N = True

USE_TZ = True


# Статика: исходники лежат в <app>/static/<app>/, collectstatic собирает их в /static
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'static'

# Файлы, загруженные пользователями (аватарки)
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
