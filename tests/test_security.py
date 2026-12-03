"""Тесты безопасности: хеширование паролей, SQL-инъекции, XSS."""
import html
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from shop.models import Category, Coffee


class SecurityTestCase(TestCase):
    def setUp(self):
        self.raw_password = "MySecretPassword999!"
        self.user = User.objects.create_user(
            username="sec_user", password=self.raw_password
        )
        self.cat = Category.objects.create(name="Дрип-пакеты", slug="drip")

    def test_password_is_hashed_in_db(self):
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.password, self.raw_password)
        self.assertTrue(self.user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(self.user.check_password(self.raw_password))

    def test_sql_injection_protection_in_search(self):
        Coffee.objects.create(
            category=self.cat,
            name="Гватемала",
            description="Шоколад",
            price=Decimal("1000.00"),
            roast_level="Средняя",
        )
        # Попытка SQL-инъекции через параметр поиска
        malicious_query = "' OR 1=1; DROP TABLE shop_coffee; --"
        response = self.client.get(f"/api/coffees/?search={malicious_query}")

        self.assertEqual(response.status_code, 200)
        # Таблица не удалена, инъекция воспринята как обычная строка поиска (0 совпадений)
        self.assertEqual(len(response.json()), 0)
        self.assertEqual(Coffee.objects.count(), 1)

    def test_sql_injection_protection_in_ordering(self):
        Coffee.objects.create(
            category=self.cat,
            name="Кения",
            description="Ягоды",
            price=Decimal("1200.00"),
            roast_level="Светлая",
        )
        response = self.client.get("/api/coffees/?ordering=price; DROP TABLE shop_coffee")
        # Неизвестное поле сортировки игнорируется, таблица цела
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Coffee.objects.count(), 1)

    def test_xss_escaping_in_templates(self):
        # Создание объекта с XSS-полезной нагрузкой
        xss_payload = '<script>alert("XSS")</script>'
        Coffee.objects.create(
            category=self.cat,
            name=xss_payload,
            description="Тест",
            price=Decimal("500.00"),
            roast_level="Светлая",
        )

        # Проверка экранирования на странице админки
        User.objects.create_superuser(
            username="admin", email="a@b.c", password="Password123!"
        )
        self.client.login(username="admin", password="Password123!")
        response = self.client.get("/admin/shop/coffee/")
        page = response.content.decode("utf-8")

        self.assertNotIn('<script>alert("XSS")</script>', page)
        self.assertIn(html.escape('<script>alert("XSS")</script>'), page)

    def test_xss_payload_is_returned_as_json_data(self):
        # API отдаёт данные в JSON, а экранирование выполняет Vue через {{ }}
        xss_payload = "<script>alert('xss')</script>"
        Coffee.objects.create(
            category=self.cat,
            name=xss_payload,
            description="Тест",
            price=Decimal("500.00"),
            roast_level="Светлая",
        )
        response = self.client.get("/api/coffees/")
        self.assertIn("application/json", response["Content-Type"])
        self.assertEqual(response.json()[0]["name"], xss_payload)
