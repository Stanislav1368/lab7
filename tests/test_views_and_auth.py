"""Тесты представлений: HTTP-статусы, права ролей, редиректы."""
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from shop.models import Category, Coffee, Order


class ViewsAndAuthTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="regular", password="UserPass123!"
        )
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@shop.ru", password="AdminPass123!"
        )
        self.category = Category.objects.create(name="Молотый", slug="ground")
        self.coffee = Coffee.objects.create(
            category=self.category,
            name="Бразилия Сантос",
            description="Ореховый вкус",
            price=Decimal("900.00"),
            roast_level="Средняя",
        )

    def test_public_pages_and_404(self):
        # Главная страница и API каталога доступны всем (200)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/api/coffees/").status_code, 200)
        # Несуществующий URL возвращает 404
        self.assertEqual(self.client.get("/non-existent-url/").status_code, 404)

    def test_login_and_register_pages(self):
        self.assertEqual(self.client.get("/accounts/login/").status_code, 200)
        self.assertEqual(self.client.get("/accounts/register/").status_code, 200)

    def test_register_creates_user_and_redirects(self):
        response = self.client.post(
            "/accounts/register/",
            {
                "username": "newbie",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="newbie").exists())

    def test_register_with_invalid_data_shows_errors(self):
        response = self.client.post(
            "/accounts/register/",
            {"username": "newbie", "password1": "123", "password2": "456"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="newbie").exists())

    def test_register_redirects_authenticated_user(self):
        self.client.login(username="regular", password="UserPass123!")
        self.assertEqual(self.client.get("/accounts/register/").status_code, 302)

    def test_guest_access_restrictions(self):
        # Гость не может оформить заказ (403 Forbidden в DRF)
        response = self.client.post(
            "/api/orders/create/",
            {"items": [], "address": "Москва"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

        # Гость перенаправляется на страницу входа при попытке зайти в админку (302)
        admin_resp = self.client.get("/admin/")
        self.assertEqual(admin_resp.status_code, 302)
        self.assertIn("/admin/login/", admin_resp.url)

    def test_regular_user_permissions(self):
        self.client.login(username="regular", password="UserPass123!")
        # Обычный пользователь не имеет доступа в админку (редирект на логин админки)
        admin_resp = self.client.get("/admin/")
        self.assertEqual(admin_resp.status_code, 302)

    def test_regular_user_can_order(self):
        self.client.login(username="regular", password="UserPass123!")
        response = self.client.post(
            "/api/orders/create/",
            {"items": [{"id": self.coffee.id, "quantity": 1}], "address": "Москва"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

    def test_orders_page_requires_login(self):
        # Гость перенаправляется на страницу входа
        response = self.client.get("/orders/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_orders_page_shows_only_own_orders(self):
        other = User.objects.create_user(username="other", password="OtherPass123!")
        Order.objects.create(user=other, address="Чужой адрес")
        Order.objects.create(user=self.user, address="Мой адрес")

        self.client.login(username="regular", password="UserPass123!")
        response = self.client.get("/orders/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Мой адрес")
        self.assertNotContains(response, "Чужой адрес")

    def test_orders_page_shows_all_orders_to_admin(self):
        other = User.objects.create_user(username="other2", password="OtherPass123!")
        Order.objects.create(user=other, address="Заказ другого покупателя")

        self.client.login(username="admin", password="AdminPass123!")
        response = self.client.get("/orders/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Заказ другого покупателя")

    def test_admin_access_and_login_redirect(self):
        # Проверка редиректа после успешного логина
        login_resp = self.client.post(
            "/accounts/login/", {"username": "admin", "password": "AdminPass123!"}
        )
        self.assertEqual(login_resp.status_code, 302)

        # Админ имеет полный доступ к панели управления (200)
        admin_resp = self.client.get("/admin/")
        self.assertEqual(admin_resp.status_code, 200)

    def test_admin_sees_export_page(self):
        self.client.login(username="admin", password="AdminPass123!")
        self.assertEqual(
            self.client.get("/admin/shop/coffee/export-xlsx/").status_code, 200
        )
