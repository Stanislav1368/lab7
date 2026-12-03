"""Корневые маршруты проекта."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from shop.views import BootstrapAuthenticationForm, index, orders, register

urlpatterns = [
    path("admin/", admin.site.urls),
    # Главная страница с каталогом (Vue 3)
    path("", index, name="index"),
    # Страница со списком заказов (только для авторизованных)
    path("orders/", orders, name="orders"),
    # Стандартные страницы входа/выхода Django
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=BootstrapAuthenticationForm,
        ),
        name="login",
    ),
    # В Django 5 выход выполняется только POST-запросом (защита от CSRF)
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/register/", register, name="register"),
    # REST API магазина
    path("api/", include("shop.urls")),
]

# В dev-режиме Django сам отдаёт загруженные картинки товаров
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
