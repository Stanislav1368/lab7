"""Тесты выгрузки отчёта в XLSX через админ-панель."""
from decimal import Decimal
from io import BytesIO

import openpyxl
from django.contrib.auth.models import User
from django.test import TestCase

from shop.models import Category, Coffee


class AdminXlsxExportTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", email="a@a.ru", password="AdminPassword123!"
        )
        self.cat = Category.objects.create(name="Капсулы", slug="capsules")
        Coffee.objects.create(
            category=self.cat,
            name="Эспрессо Классик",
            description="Крепкий",
            price=Decimal("650.00"),
            roast_level="Темная",
        )

    def test_xlsx_export_selected_columns_and_data(self):
        self.client.login(username="admin", password="AdminPassword123!")
        response = self.client.post(
            "/admin/shop/coffee/export-xlsx/",
            {"model_name": "coffee", "fields": "name, price"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        # Чтение сгенерированного Excel-файла из памяти
        wb = openpyxl.load_workbook(BytesIO(response.content))
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))

        # Проверка заголовков (только выбранные колонки)
        self.assertEqual(rows[0], ("name", "price"))
        # Проверка содержимого
        self.assertEqual(rows[1], ("Эспрессо Классик", "650.00"))

    def test_export_only_selected_tables(self):
        # Выгружаем другую таблицу — лист называется по ключу модели
        self.client.login(username="admin", password="AdminPassword123!")
        response = self.client.post(
            "/admin/shop/coffee/export-xlsx/",
            {"model_name": "category", "fields": "id, name"},
        )

        wb = openpyxl.load_workbook(BytesIO(response.content))
        self.assertEqual(wb.active.title, "category")
        self.assertEqual(
            [cell.value for cell in wb.active[1]], ["id", "name"]
        )

    def test_export_rejects_forbidden_field(self):
        self.client.login(username="admin", password="AdminPassword123!")
        response = self.client.post(
            "/admin/shop/coffee/export-xlsx/",
            {"model_name": "coffee", "fields": "id, password"},
        )

        # Форма вернулась с ошибкой, файл не отдан
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("spreadsheetml", response.get("Content-Type", ""))

    def test_export_with_datetime_and_relation_fields(self):
        # Покрываем выгрузку связанного объекта (категория) и даты created_at
        self.client.login(username="admin", password="AdminPassword123!")
        response = self.client.post(
            "/admin/shop/coffee/export-xlsx/",
            {"model_name": "coffee", "fields": "id, category, created_at"},
        )

        self.assertEqual(response.status_code, 200)
        wb = openpyxl.load_workbook(BytesIO(response.content))
        rows = list(wb.active.iter_rows(values_only=True))

        self.assertEqual(rows[0], ("id", "category", "created_at"))
        self.assertEqual(rows[1][1], "Капсулы")
        self.assertIsNotNone(rows[1][2])

    def test_export_requires_admin(self):
        # Гость перенаправляется на страницу входа админки
        response = self.client.post(
            "/admin/shop/coffee/export-xlsx/",
            {"model_name": "coffee", "fields": "id"},
        )
        self.assertEqual(response.status_code, 302)
