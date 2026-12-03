from django.contrib.auth.models import User
from django.db import models


class TimeStampedModel(models.Model):
    """Абстрактная базовая модель с общими полями даты создания и обновления."""

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    """Таблица 1: категории кофе (в зерне, молотый, капсулы)."""

    name = models.CharField(max_length=100, verbose_name="Название категории")
    slug = models.SlugField(unique=True, verbose_name="Слаг")

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ("name",)

    def __str__(self):
        return self.name


class Coffee(TimeStampedModel):
    """Таблица 2: товары (кофе). Связана с Category (1—N)."""

    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name="coffees",
        verbose_name="Категория",
    )
    name = models.CharField(max_length=150, verbose_name="Название сорта")
    description = models.TextField(verbose_name="Описание и ноты вкуса")
    price = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="Цена")
    roast_level = models.CharField(max_length=50, verbose_name="Степень обжарки")
    image = models.ImageField(
        upload_to="coffee_images/", blank=True, null=True, verbose_name="Фото"
    )

    class Meta:
        verbose_name = "Кофе"
        verbose_name_plural = "Кофе"
        ordering = ("-created_at",)

    def __str__(self):
        return self.name


class Order(TimeStampedModel):
    """Таблица 3: заказы. Связана с User (1—N) и OrderItem (1—N)."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="orders",
        verbose_name="Покупатель",
    )
    address = models.CharField(max_length=255, verbose_name="Адрес доставки")
    total_price = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name="Общая сумма"
    )
    is_completed = models.BooleanField(default=False, verbose_name="Выполнен")

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        ordering = ("-created_at",)

    def __str__(self):
        return f"Заказ #{self.id} от {self.user.username}"


class OrderItem(TimeStampedModel):
    """Таблица 4: позиции заказа. Связана с Order и Coffee."""

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Заказ",
    )
    coffee = models.ForeignKey(
        Coffee, on_delete=models.CASCADE, verbose_name="Кофе"
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name="Количество")

    class Meta:
        verbose_name = "Позиция заказа"
        verbose_name_plural = "Позиции заказа"

    def __str__(self):
        return f"{self.coffee.name} × {self.quantity}"
