"""Тесты моделей: создание, связи, timestamps, ограничения и валидация."""
import time
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from shop.models import Category, Coffee, Order, OrderItem


class ModelsTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer", password="StrongPassword123!"
        )
        self.category = Category.objects.create(name="В зернах", slug="beans")
        self.coffee = Coffee.objects.create(
            category=self.category,
            name="Эфиопия Иргачефф",
            description="Цветочные и цитрусовые ноты",
            price=Decimal("1250.00"),
            roast_level="Светлая",
        )

    def test_models_creation_and_relations(self):
        # Проверка сохранения и связей ForeignKey
        self.assertEqual(Category.objects.count(), 1)
        self.assertEqual(Coffee.objects.count(), 1)
        self.assertEqual(self.coffee.category, self.category)
        self.assertIn(self.coffee, self.category.coffees.all())

        order = Order.objects.create(
            user=self.user,
            address="г. Москва, ул. Кофейная, 1",
            total_price=Decimal("2500.00"),
        )
        item = OrderItem.objects.create(
            order=order, coffee=self.coffee, quantity=2
        )

        self.assertEqual(order.user, self.user)
        self.assertEqual(item.order, order)
        self.assertEqual(item.coffee, self.coffee)
        self.assertIn(item, order.items.all())

    def test_abstract_timestamps_auto_fill(self):
        # Проверка полей created_at и updated_at из TimeStampedModel
        self.assertIsNotNone(self.coffee.created_at)
        self.assertIsNotNone(self.coffee.updated_at)
        old_updated = self.coffee.updated_at

        time.sleep(0.01)
        self.coffee.price = Decimal("1300.00")
        self.coffee.save()
        self.coffee.refresh_from_db()

        self.assertGreater(self.coffee.updated_at, old_updated)

    def test_created_at_does_not_change_on_update(self):
        created = self.coffee.created_at
        self.coffee.name = "Новое название"
        self.coffee.save()
        self.coffee.refresh_from_db()

        self.assertEqual(self.coffee.created_at, created)

    def test_unique_slug_constraint(self):
        # Проверка уникальности slug на уровне БД
        with self.assertRaises(IntegrityError):
            Category.objects.create(name="Другая категория", slug="beans")

    def test_model_validation_max_length(self):
        # Проверка валидации длины поля через full_clean()
        invalid_coffee = Coffee(
            category=self.category,
            name="A" * 200,  # max_length=150
            description="Описание",
            price=Decimal("500.00"),
            roast_level="Средняя",
        )
        with self.assertRaises(ValidationError):
            invalid_coffee.full_clean()

    def test_cascade_delete(self):
        # При удалении заказа его позиции тоже удаляются
        order = Order.objects.create(user=self.user, address="Адрес")
        OrderItem.objects.create(order=order, coffee=self.coffee, quantity=1)

        order.delete()

        self.assertEqual(OrderItem.objects.count(), 0)

    def test_str_methods(self):
        self.assertEqual(str(self.category), "В зернах")
        self.assertEqual(str(self.coffee), "Эфиопия Иргачефф")
        self.assertIn("Заказ", str(Order.objects.create(user=self.user, address="A")))

    def test_order_item_str(self):
        order = Order.objects.create(user=self.user, address="A")
        item = OrderItem.objects.create(order=order, coffee=self.coffee, quantity=3)

        self.assertEqual(str(item), "Эфиопия Иргачефф × 3")
