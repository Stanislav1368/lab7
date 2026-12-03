"""Миграция с тестовыми (демонстрационными) данными каталога."""
from django.db import migrations

CATEGORIES = [
    ("В зерне", "zerno"),
    ("Молотый", "molotyy"),
    ("Капсулы", "kapsuly"),
]

COFFEES = [
    {
        "name": "Arabica Ethiopia",
        "category": "zerno",
        "description": "Светлая обжарка, ноты цитруса и жасмина.",
        "price": "790.00",
        "roast_level": "Светлая",
    },
    {
        "name": "Arabica Colombia",
        "category": "zerno",
        "description": "Сбалансированный вкус, карамель и орехи.",
        "price": "720.00",
        "roast_level": "Средняя",
    },
    {
        "name": "Espresso Blend",
        "category": "zerno",
        "description": "Плотный бленд для эспрессо: шоколад и специи.",
        "price": "640.00",
        "roast_level": "Тёмная",
    },
    {
        "name": "Filter Blend молотый",
        "category": "molotyy",
        "description": "Помол под воронку, ягодная кислинка.",
        "price": "580.00",
        "roast_level": "Средняя",
    },
    {
        "name": "Decaf молотый",
        "category": "molotyy",
        "description": "Без кофеина, мягкий вкус какао.",
        "price": "610.00",
        "roast_level": "Средняя",
    },
    {
        "name": "Капсулы Lungo (10 шт.)",
        "category": "kapsuly",
        "description": "Для капсульных кофемашин, интенсивность 6.",
        "price": "450.00",
        "roast_level": "Средняя",
    },
]


def create_demo_data(apps, schema_editor):
    """Создаём категории и сорта кофе при первом запуске."""
    Category = apps.get_model("shop", "Category")
    Coffee = apps.get_model("shop", "Coffee")

    categories = {}
    for name, slug in CATEGORIES:
        categories[slug], _ = Category.objects.get_or_create(
            slug=slug, defaults={"name": name}
        )

    for data in COFFEES:
        Coffee.objects.get_or_create(
            name=data["name"],
            defaults={
                "category": categories[data["category"]],
                "description": data["description"],
                "price": data["price"],
                "roast_level": data["roast_level"],
            },
        )


def delete_demo_data(apps, schema_editor):
    """Откат миграции: удаляем только демонстрационные записи."""
    Coffee = apps.get_model("shop", "Coffee")
    Category = apps.get_model("shop", "Category")

    Coffee.objects.filter(name__in=[item["name"] for item in COFFEES]).delete()
    Category.objects.filter(slug__in=[slug for _, slug in CATEGORIES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_demo_data, delete_demo_data),
    ]
