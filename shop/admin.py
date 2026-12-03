from datetime import datetime
from decimal import Decimal

import openpyxl
from django import forms
from django.contrib import admin
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import path
from django.utils import timezone

from .models import Category, Coffee, Order, OrderItem

# Словарь доступных для выгрузки моделей
EXPORT_MODELS = {
    "coffee": ("Товары (Кофе)", Coffee),
    "order": ("Заказы", Order),
    "category": ("Категории", Category),
}


class ExportForm(forms.Form):
    """Форма выбора таблицы и полей для выгрузки в XLSX."""

    model_name = forms.ChoiceField(
        choices=[(key, value[0]) for key, value in EXPORT_MODELS.items()],
        label="Выберите таблицу",
    )
    fields = forms.CharField(
        label="Поля для выгрузки",
        help_text="Укажите поля через запятую (например: id, name, price, created_at)",
    )

    def clean(self):
        """Проверяем, что выбраны только реальные поля модели.

        Это защищает от обращения к произвольным атрибутам объектов.
        """
        cleaned = super().clean()
        model_name = cleaned.get("model_name")
        raw_fields = cleaned.get("fields")
        if not model_name or not raw_fields:
            return cleaned

        model = EXPORT_MODELS[model_name][1]
        allowed = {field.name for field in model._meta.fields}
        fields = [field.strip() for field in raw_fields.split(",") if field.strip()]

        if not fields:
            raise forms.ValidationError("Укажите хотя бы одно поле.")

        invalid = [field for field in fields if field not in allowed]
        if invalid:
            raise forms.ValidationError(
                f"Недопустимые поля: {', '.join(invalid)}. "
                f"Доступные поля: {', '.join(sorted(allowed))}."
            )

        cleaned["fields_list"] = fields
        return cleaned


class OrderItemInline(admin.TabularInline):
    """Позиции заказа отображаются внутри карточки заказа."""

    model = OrderItem
    extra = 0
    readonly_fields = ("coffee", "quantity")


@admin.register(Coffee)
class CoffeeAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "roast_level", "created_at")
    list_filter = ("category", "roast_level")
    search_fields = ("name", "description")
    # Добавляем кнопку перехода к выгрузке в списке товаров
    change_list_template = "admin/coffee_changelist.html"

    def get_urls(self):
        """Регистрируем собственный URL админки для экспорта."""
        custom_urls = [
            path(
                "export-xlsx/",
                self.admin_site.admin_view(self.export_xlsx_view),
                name="export_xlsx",
            ),
        ]
        return custom_urls + super().get_urls()

    @staticmethod
    def _prepare_value(value):
        """Приводим значение к типу, который умеет записывать openpyxl."""
        if value is None:
            return ""
        # Цену выгружаем строкой, чтобы сохранить точность ("650.00")
        if isinstance(value, Decimal):
            return str(value)
        # openpyxl не поддерживает timezone-aware datetime
        if isinstance(value, datetime) and timezone.is_aware(value):
            return timezone.localtime(value).replace(tzinfo=None)
        if isinstance(value, (int, float, str, datetime, bool)):
            return value
        # Связанные объекты (например, категория) и файлы выгружаем строкой
        return str(value)

    def export_xlsx_view(self, request):
        """Формирует и отдаёт .xlsx с выбранными таблицей и полями."""
        if request.method == "POST":
            form = ExportForm(request.POST)
            if form.is_valid():
                model_key = form.cleaned_data["model_name"]
                selected_fields = form.cleaned_data["fields_list"]
                model_class = EXPORT_MODELS[model_key][1]

                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = model_key
                # Заголовки столбцов
                worksheet.append(selected_fields)

                for obj in model_class.objects.all():
                    row = [
                        self._prepare_value(getattr(obj, field, ""))
                        for field in selected_fields
                    ]
                    worksheet.append(row)

                response = HttpResponse(
                    content_type=(
                        "application/vnd.openxmlformats-officedocument"
                        ".spreadsheetml.sheet"
                    )
                )
                response["Content-Disposition"] = (
                    f'attachment; filename="{model_key}_report.xlsx"'
                )
                workbook.save(response)
                return response
        else:
            form = ExportForm()

        return render(request, "admin/export_form.html", {"form": form})


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "address", "total_price", "is_completed", "created_at")
    list_filter = ("is_completed", "created_at")
    search_fields = ("user__username", "address")
    inlines = (OrderItemInline,)


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "coffee", "quantity")
