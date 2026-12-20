"""
Django settings for the QueueLess project.

Every secret (database password, email password, SMS key)
is read from a .env file, so nothing private is written in the code.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# BASE_DIR is the folder that holds manage.py
BASE_DIR = Path(__file__).resolve().parent.parent

# Read the .env file that sits next to manage.py
load_dotenv(BASE_DIR / ".env")


def env(key, default=""):
    """Small helper: read a value from .env, or use the default."""
    value = os.getenv(key)
    if value is None or value == "":
        return default
    return value


def env_bool(key, default=False):
    """Read a True/False value from .env (accepts true, 1, yes)."""
    value = env(key, str(default)).strip().lower()
    return value in ("1", "true", "yes", "on")


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env("SECRET_KEY", "dev-only-change-me-in-env-file")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env_bool("DEBUG", True)

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
extra_hosts = env("ALLOWED_HOSTS", "")
if extra_hosts:
    for host in extra_hosts.split(","):
        host = host.strip()
        if host:
            ALLOWED_HOSTS.append(host)

CSRF_TRUSTED_ORIGINS = []
extra_origins = env("CSRF_TRUSTED_ORIGINS", "")
if extra_origins:
    for origin in extra_origins.split(","):
        origin = origin.strip()
        if origin:
            CSRF_TRUSTED_ORIGINS.append(origin)


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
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

ROOT_URLCONF = 'queueless.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / "templates"],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.notification_settings',
            ],
        },
    },
]

WSGI_APPLICATION = 'queueless.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

# DB_ENGINE=sqlite (default) keeps things simple for a first run.
# DB_ENGINE=postgresql switches to PostgreSQL using the DB_* values from .env.
# DB_ENGINE=mysql switches to MySQL using the DB_* values from .env.

DB_ENGINE = env("DB_ENGINE", "sqlite").strip().lower()

if DB_ENGINE in ("postgresql", "postgres", "pgsql"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME", "queueless"),
            "USER": env("DB_USER", "queueless"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "5432"),
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "60")),
        }
    }
elif DB_ENGINE == "mysql":
    import pymysql

    # PyMySQL pretends to be the mysqlclient package that Django expects
    pymysql.install_as_MySQLdb()

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("DB_NAME", "queueless"),
            "USER": env("DB_USER", "root"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = "en-in"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ---------------------------------------------------------------------------
# Login and logout
# ---------------------------------------------------------------------------

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"


# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration

# If EMAIL_HOST is empty, emails are printed in the terminal instead of sent,
# so the project works on day one without any email account.

EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "QueueLess <no-reply@queueless.local>")

# Where the Contact us messages and the site notices are sent.
# This is the site owner's own inbox, not a customer address.
SITE_OWNER_EMAIL = env("SITE_OWNER_EMAIL", EMAIL_HOST_USER)

if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"


# ---------------------------------------------------------------------------
# Alert timing
# ---------------------------------------------------------------------------

# The two "your turn is near" alerts, in minutes of estimated waiting time
NOTIFY_FIRST_MINUTES = int(env("NOTIFY_FIRST_MINUTES", "60"))
NOTIFY_SECOND_MINUTES = int(env("NOTIFY_SECOND_MINUTES", "20"))


# ---------------------------------------------------------------------------
# Optional SMS (Fast2SMS) - off by default
# ---------------------------------------------------------------------------

SMS_ENABLED = env_bool("SMS_ENABLED", False)
FAST2SMS_API_KEY = env("FAST2SMS_API_KEY", "")


# ---------------------------------------------------------------------------
# Security switches for production
# ---------------------------------------------------------------------------

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
