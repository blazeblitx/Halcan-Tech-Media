from pathlib import Path
import os
BASE_DIR=Path(__file__).resolve().parent.parent
SECRET_KEY=os.environ.get('HALCAN_SECRET','local-development-only-change-before-launch')
DEBUG=os.environ.get('HALCAN_DEBUG','1')=='1'
ALLOWED_HOSTS=['localhost','127.0.0.1','testserver']
INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','core','operations','finance','django.contrib.admin']
MIDDLEWARE=['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware']
ROOT_URLCONF='halcan.urls'
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages','core.offerings.services_nav']}}]
DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'db.sqlite3'}}
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
LOGIN_URL='/signin/'
TIME_ZONE='Asia/Kolkata'
USE_TZ=True
STATIC_URL='/static/'
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE='Lax'
AUTH_PASSWORD_VALIDATORS=[{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'}]

# Use the supplied React Bits renderer automatically when its bundle is available.
HALCAN_AERO_WEBGPU = all((BASE_DIR / 'core/static/core' / name).is_file() for name in
                         ('aero-webgpu.min.js', 'aero-webgpu.min.css'))

# Production hosting configuration
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")

if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS = [f"https://{RENDER_HOST}"]

if os.environ.get("DATABASE_URL"):
    import dj_database_url

    DATABASES["default"] = dj_database_url.config(
        conn_max_age=60,
        ssl_require=True
    )

STATIC_ROOT = BASE_DIR / "staticfiles"

# Local runserver serves static files through django.contrib.staticfiles.
if RENDER_HOST or not DEBUG:
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

WSGI_APPLICATION = "halcan.wsgi.application"

if not DEBUG:
    # Accept the existing Render SECRET_KEY variable or the Halcan-specific override.
    SECRET_KEY = os.environ.get("HALCAN_SECRET") or os.environ["SECRET_KEY"]
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO", "https"
    )
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
