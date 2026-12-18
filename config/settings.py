import os
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent

def _load_env():
    f = BASE_DIR / '.env'
    if f.exists():
        for line in f.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
_load_env()

SECRET_KEY = os.environ.get('SECRET_KEY', 'moimingle-dev-key-change-me-in-production')
# On Railway the app runs in production mode unless DEBUG is explicitly turned on.
ON_RAILWAY = bool(os.environ.get('RAILWAY_PROJECT_ID') or os.environ.get('RAILWAY_ENVIRONMENT_NAME') or os.environ.get('RAILWAY_PUBLIC_DOMAIN'))
DEBUG = os.environ.get('DEBUG', '0' if ON_RAILWAY else '1').strip().lower() in ('1', 'true', 'yes')
from django.core.exceptions import ImproperlyConfigured
if not DEBUG and SECRET_KEY.startswith('moimingle-dev-key'):
    raise ImproperlyConfigured('Set a real SECRET_KEY environment variable when DEBUG=0.')

# ---- Hosts / HTTPS (Railway) ----
if DEBUG:
    ALLOWED_HOSTS = ['*']
else:
    ALLOWED_HOSTS = [h.strip() for h in os.environ.get('ALLOWED_HOSTS', '').split(',') if h.strip()]
    if os.environ.get('RAILWAY_PUBLIC_DOMAIN'):
        ALLOWED_HOSTS.append(os.environ['RAILWAY_PUBLIC_DOMAIN'])
    ALLOWED_HOSTS.append('.up.railway.app')
CSRF_TRUSTED_ORIGINS = [('https://*' + h) if h.startswith('.') else ('https://' + h) for h in ALLOWED_HOSTS if h != '*']
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 86400

# MOIMINGLE rules
STUDENT_EMAIL_DOMAIN = 'students.mu.ac.ke'
ADMIN_EMAILS = ['cpe367125@students.mu.ac.ke', 'franciswakahia28@gmail.com']

INSTALLED_APPS = [
    'daphne',
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'channels',
    'accounts',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
]
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.debug', 'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages', 'accounts.context.unread',
    ]},
}]
WSGI_APPLICATION = 'config.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
if DATABASE_URL:   # Supabase Postgres (production)
    import dj_database_url
    _pooled_txn = ':6543/' in DATABASE_URL
    DATABASES['default'] = dj_database_url.parse(DATABASE_URL, conn_max_age=0 if _pooled_txn else 60, conn_health_checks=not _pooled_txn)
    DATABASES['default'].setdefault('OPTIONS', {})['sslmode'] = 'require'
    if _pooled_txn:
        DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True
AUTH_USER_MODEL = 'accounts.User'
AUTH_PASSWORD_VALIDATORS = [{'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 6}}]
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Nairobi'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/home/'
LOGOUT_REDIRECT_URL = '/'

ASGI_APPLICATION = 'config.asgi.application'
CHANNEL_LAYERS = {'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}}

# ---- File storage: Supabase when keys are present, local disk otherwise ----
SUPABASE_URL = os.environ.get('SUPABASE_URL', '').strip()
SUPABASE_SERVICE_KEY = os.environ.get('SUPABASE_SERVICE_KEY', '').strip()
SUPABASE_BUCKET = os.environ.get('SUPABASE_BUCKET', 'moimingle').strip()
USE_SUPABASE = bool(SUPABASE_URL and SUPABASE_SERVICE_KEY)
STORAGES = {
    'default': {'BACKEND': 'accounts.storage.SupabaseStorage' if USE_SUPABASE else 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}

# Serve CSS/JS ourselves (needed because Daphne does not serve static files in production).
# USE_FINDERS makes it work even if collectstatic did not run.
try:
    import whitenoise  # noqa: F401
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
    WHITENOISE_USE_FINDERS = True
    WHITENOISE_AUTOREFRESH = DEBUG
    if not DEBUG:
        STORAGES['staticfiles']['BACKEND'] = 'whitenoise.storage.CompressedStaticFilesStorage'
except ImportError:
    pass
if not DEBUG:
    if not USE_SUPABASE:
        raise ImproperlyConfigured('Production needs SUPABASE_URL and SUPABASE_SERVICE_KEY so photos are not lost on redeploy.')
