"""Интеграционные тесты заказа, API каталога и производительности."""
import json
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from shop.models import Category, Coffee, Order, OrderItem


class OrderAndApiIntegrationTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="customer", password="CustomerPass123!"
        )
        self.cat = Category.objects.create(name="Зерно", slug="beans")
        self.c1 = Coffee.objects.create(
            category=self.cat,
            name="Колумбия Супремо",
            description="Карамель",
            price=Decimal("1100.00"),
            roast_level="Средняя",
        )
        self.c2 = Coffee.objects.create(
            category=self.cat,
            name="Кения АА",
            description="Ягоды",
            price=Decimal("1500.00"),
            roast_level="Светлая",
        )

    def test_full_order_lifecycle(self):
        self.client.login(username="customer", password="CustomerPass123!")
        initial_orders = Order.objects.count()
        initial_items = OrderItem.objects.count()

        payload = {
            "address": "г. Санкт-Петербург, Невский пр., 10",
            "items": [
                {"id": self.c1.id, "quantity": 2},
                {"id": self.c2.id, "quantity": 1},
            ],
        }
        response = self.client.post(
            "/api/orders/create/", data=json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)

        # Проверка изменения состояния БД
        self.assertEqual(Order.objects.count(), initial_orders + 1)
        self.assertEqual(OrderItem.objects.count(), initial_items + 2)

        order = Order.objects.latest("id")
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total_price, Decimal("3700.00"))

    def test_order_with_empty_cart_is_rejected(self):
        self.client.login(username="customer", password="CustomerPass123!")
        response = self.client.post(
            "/api/orders/create/",
            data=json.dumps({"address": "Москва", "items": []}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_order_with_unknown_coffee_is_rejected(self):
        self.client.login(username="customer", password="CustomerPass123!")
        response = self.client.post(
            "/api/orders/create/",
            data=json.dumps({"address": "Москва", "items": [{"id": 99999, "quantity": 1}]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_order_without_address_is_rejected(self):
        self.client.login(username="customer", password="CustomerPass123!")
        response = self.client.post(
            "/api/orders/create/",
            data=json.dumps({"address": "", "items": [{"id": self.c1.id, "quantity": 1}]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_order_with_zero_quantity_is_rejected(self):
        self.client.login(username="customer", password="CustomerPass123!")
        response = self.client.post(
            "/api/orders/create/",
            data=json.dumps({"address": "Москва", "items": [{"id": self.c1.id, "quantity": 0}]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_order_with_invalid_quantity_type_is_rejected(self):
        self.client.login(username="customer", password="CustomerPass123!")
        response = self.client.post(
            "/api/orders/create/",
            data=json.dumps({"address": "Москва", "items": [{"id": self.c1.id, "quantity": "abc"}]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_search_and_ordering_api(self):
        # Тест поиска по ключевому слову
        res_search = self.client.get("/api/coffees/?search=Кения")
        data_search = res_search.json()
        self.assertEqual(len(data_search), 1)
        self.assertEqual(data_search[0]["name"], "Кения АА")

        # Тест сортировки по убыванию цены
        res_order = self.client.get("/api/coffees/?ordering=-price")
        data_order = res_order.json()
        self.assertEqual(data_order[0]["name"], "Кения АА")
        self.assertEqual(data_order[1]["name"], "Колумбия Супремо")

    def test_no_n_plus_one_queries(self):
        # Проверка, что список товаров не генерирует N+1 запросов
        with self.assertNumQueries(1):
            res = self.client.get("/api/coffees/")
            self.assertEqual(res.status_code, 200)
