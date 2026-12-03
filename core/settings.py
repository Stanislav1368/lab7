"""
Настройки Django для интернет-магазина кофе.

Параметры подключения к PostgreSQL берутся из переменных окружения,
которые заданы в docker-compose.yml.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# В учебном проекте ключ можно не менять; для продакшена задайте свой.
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-coffee-shop-dev-key")

DEBUG = os.getenv("DEBUG", "1") == "1"

# Для учебного стенда разрешаем любые хосты (доступ через localhost и по IP).
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # REST API каталога и оформления заказа
    "rest_framework",
    # Приложение магазина
    "shop",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Общие шаблоны проекта: главная страница, вход/регистрация, админка
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"

# --- База данных PostgreSQL ----------------------------------------------
# Значения по умолчанию совпадают с docker-compose.yml.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "coffee_db"),
        "USER": os.getenv("POSTGRES_USER", "coffee_user"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "coffee_password"),
        "HOST": os.getenv("POSTGRES_HOST", "db"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
    }
}

# Валидаторы пароля Django.
# CommonPasswordValidator (проверка «пароль слишком распространён») отключён,
# чтобы на учебном стенде можно было задавать простые демонстрационные пароли.
# Хеширование паролей (PBKDF2) при этом остаётся включённым.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

# --- Статика и медиа ------------------------------------------------------
STATIC_URL = "/static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Аутентификация -------------------------------------------------------
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# Фронтенд на Axios читает csrftoken из cookie и отправляет его
# в заголовке X-CSRFToken при POST-запросах.
CSRF_COOKIE_HTTPONLY = False

# --- Django REST Framework ------------------------------------------------
REST_FRAMEWORK = {
    # Сессионная аутентификация: POST-запросы защищены CSRF-токеном.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    # По умолчанию API открыт; ограничения задаются во вьюхах.
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
}
