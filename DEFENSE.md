# Защита проекта «Интернет-магазин кофе» — пошаговое пояснение с кодом

Файл-шпаргалка для защиты работы: что показывать, что говорить и какой код
демонстрировать. Порядок разделов — это рекомендуемая последовательность рассказа.

---

## 0. Что запустить перед защитой

```bash
cd coffee_shop
docker-compose up --build -d                       # поднять web + db
docker-compose exec web python manage.py loaddata demo        # демо-каталог
docker-compose exec web python manage.py createsuperuser      # админ (admin / adminpass123)
```

Адреса:

| Раздел | URL |
|---|---|
| Каталог | http://localhost:8000/ |
| Заказы | http://localhost:8000/orders/ |
| Админ-панель | http://localhost:8000/admin/ |
| API каталога | http://localhost:8000/api/coffees/ |

Если после правки кода изменения не видны — `docker-compose restart web`.

---

## 1. Архитектура: что куда идёт

```
Браузер (Vue 3 + Bootstrap, templates/index.html)
   │  axios  GET /api/coffees/?search=&ordering=
   │  axios  POST /api/orders/create/   (заголовок X-CSRFToken)
   ▼
Django (core/urls.py)
   ├── shop/urls.py  → DRF router → CoffeeViewSet   (поиск/сортировка)
   │                 → create_order                 (оформление заказа)
   ├── /orders/      → shop.views.orders            (страница заказов)
   ├── /accounts/*   → вход, выход, регистрация
   └── /admin/       → админка + выгрузка XLSX
   ▼
PostgreSQL (модели Category, Coffee, Order, OrderItem)
```

Маршруты [`core/urls.py`](core/urls.py):

```python
urlpatterns = [
    path("admin/", admin.site.urls),
    path("", index, name="index"),                       # каталог (Vue 3)
    path("orders/", orders, name="orders"),              # список заказов
    path("accounts/login/", auth_views.LoginView.as_view(...), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/register/", register, name="register"),
    path("api/", include("shop.urls")),                  # REST API
]
```

Маршруты [`shop/urls.py`](shop/urls.py):

```python
router = DefaultRouter()
router.register("coffees", CoffeeViewSet, basename="coffee")

urlpatterns = [
    path("", include(router.urls)),                      # /api/coffees/
    path("orders/create/", create_order, name="create_order"),
]
```

---

## 2. Шаг 1. Модель данных (≥3 связанных таблицы + абстрактная модель)

**Что сказать:** «Все таблицы наследуются от абстрактной `TimeStampedModel`,
поэтому у каждой записи автоматически есть `created_at` и `updated_at`.
Четыре таблицы связаны внешними ключами».

Код [`shop/models.py`](shop/models.py):

```python
class TimeStampedModel(models.Model):
    """Абстрактная базовая модель с общими полями даты создания и обновления."""
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    name = models.CharField(max_length=100, verbose_name="Название категории")
    slug = models.SlugField(unique=True, verbose_name="Слаг")   # уникальность


class Coffee(TimeStampedModel):
    category = models.ForeignKey(Category, on_delete=models.CASCADE,
                                 related_name="coffees", verbose_name="Категория")
    name = models.CharField(max_length=150, verbose_name="Название сорта")
    description = models.TextField(verbose_name="Описание и ноты вкуса")
    price = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="Цена")
    roast_level = models.CharField(max_length=50, verbose_name="Степень обжарки")
    image = models.ImageField(upload_to="coffee_images/", blank=True, null=True)


class Order(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name="orders", verbose_name="Покупатель")
    address = models.CharField(max_length=255, verbose_name="Адрес доставки")
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_completed = models.BooleanField(default=False, verbose_name="Выполнен")


class OrderItem(TimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    coffee = models.ForeignKey(Coffee, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
```

Связи для рассказа: `Category 1—N Coffee`, `User 1—N Order`, `Order 1—N OrderItem`,
`Coffee 1—N OrderItem`.

**Как создаются таблицы:** `docker-compose exec web python manage.py migrate`
(миграция `shop/migrations/0001_initial.py` лежит в репозитории).

---

## 3. Шаг 2. Роли: гость / пользователь / администратор

**Что сказать:** «Гость — аноним, видит каталог. Пользователь — после регистрации
может оформлять заказы и видеть свои заказы. Администратор — `is_staff`, имеет
доступ в `/admin/` и к выгрузке отчётов».

Формы входа/регистрации — стандартные формы Django с Bootstrap-классами,
[`shop/views.py`](shop/views.py):

```python
class BootstrapAuthenticationForm(AuthenticationForm):
    """Стандартная форма входа Django + Bootstrap-классы для полей."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class BootstrapUserCreationForm(UserCreationForm):
    """Стандартная форма регистрации Django + Bootstrap-классы для полей."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
```

Регистрация: [`shop/views.py`](shop/views.py)

```python
def register(request):
    """Регистрация нового пользователя через стандартную UserCreationForm."""
    if request.user.is_authenticated:
        return redirect("index")
    if request.method == "POST":
        form = BootstrapUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()          # пароль хешируется Django (PBKDF2)
            login(request, user)
            return redirect("index")
    else:
        form = BootstrapUserCreationForm()
    return render(request, "registration/register.html", {"form": form})
```

В шапке [`templates/index.html`](templates/index.html) роль показывается так:

```html
{% if user.is_authenticated %}
    <span>Привет, <b>{{ user.username }}</b>!</span>
    <a href="{% url 'orders' %}">Мои заказы / Все заказы</a>
    {% if user.is_staff %}<a href="/admin/">Админ-панель</a>{% endif %}
{% else %}
    <span>Режим: <b>Гость</b></span>
    <a href="{% url 'login' %}">Войти</a> <a href="{% url 'register' %}">Регистрация</a>
{% endif %}
```

**Что показать:** зайти гостем (виден только каталог), зарегистрироваться,
затем войти админом (появляется «Админ-панель» и «Все заказы»).

---

## 4. Шаг 3. Основная услуга — оформление заказа

Это главный пункт защиты. Рассказываем путь целиком: **клиент → запрос → сервер → БД**.

### 4.1. Клиент (Vue 3): корзина и отправка

[`templates/index.html`](templates/index.html) — корзина хранится в памяти Vue:

```javascript
addToCart(coffee) {
    const found = this.cart.find(item => item.id === coffee.id);
    if (found) {
        found.quantity++;
    } else {
        this.cart.push({ ...coffee, quantity: 1 });   // снимок товара
    }
},
async submitOrder() {
    this.orderError = '';
    if (!this.address.trim()) { this.orderError = 'Укажите адрес доставки.'; return; }
    this.sending = true;
    try {
        const { data } = await axios.post('/api/orders/create/', {
            items: this.cart.map(item => ({ id: item.id, quantity: item.quantity })),
            address: this.address
        });
        alert(`Заказ №${data.order_id} оформлен на сумму ${data.total_price} ₽`);
        this.cart = [];               // очищаем корзину после успеха
        this.address = '';
    } catch (e) {
        this.orderError = e.response?.data?.detail || 'Не удалось оформить заказ.';
    } finally {
        this.sending = false;
    }
}
```

CSRF-токен подставляется автоматически (Django требует его для POST):

```javascript
axios.defaults.xsrfCookieName = 'csrftoken';
axios.defaults.xsrfHeaderName = 'X-CSRFToken';
```

Доступность формы по роли (гостю показываем предупреждение):

```html
<template v-if="auth.authenticated">
    <input v-model="address" class="form-control" placeholder="Введите адрес доставки">
    <button @click="submitOrder" class="btn btn-success">Оформить заказ</button>
</template>
<div v-else class="alert alert-warning">
    Оформление заказа доступно только зарегистрированным пользователям.
    <a :href="auth.login_url">Войдите</a>.
</div>
```

### 4.2. Сервер: приём заказа

[`shop/views.py`](shop/views.py) — декораторы задают метод и права:

```python
@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])   # только авторизованные
def create_order(request):
    """Оформление заказа — основная услуга приложения."""
    items = request.data.get("items") or []
    address = (request.data.get("address") or "").strip()

    if not address:
        return Response({"detail": "Укажите адрес доставки."}, status=400)
    if not items:
        return Response({"detail": "Корзина пуста."}, status=400)

    # 1. Сначала валидируем ВЕСЬ список, чтобы не создать заказ с ошибкой
    validated_items = []
    for item in items:
        try:
            quantity = int(item.get("quantity", 1))
        except (TypeError, ValueError):
            return Response({"detail": "Некорректное количество товара."}, status=400)
        if quantity < 1:
            return Response({"detail": "Количество должно быть больше нуля."}, status=400)
        try:
            coffee = Coffee.objects.get(pk=item.get("id"))
        except (Coffee.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Товар не найден."}, status=400)
        validated_items.append((coffee, quantity))

    # 2. Заказ и позиции создаются в ОДНОЙ транзакции
    with transaction.atomic():
        order = Order.objects.create(user=request.user, address=address)
        total = Decimal("0")
        for coffee, quantity in validated_items:
            OrderItem.objects.create(order=order, coffee=coffee, quantity=quantity)
            total += coffee.price * quantity      # сумма считается на сервере
        order.total_price = total
        order.save(update_fields=["total_price", "updated_at"])

    return Response({"status": "Заказ оформлен",
                     "order_id": order.id,
                     "total_price": str(total)})
```

**Ключевые фразы для защиты:**

* сумма и количество **не берутся с клиента** — сервер считает сам по своим ценам;
* все проверки выполняются **до** создания заказа, а запись — в `transaction.atomic()`,
  поэтому «полузаказов» не бывает;
* `@permission_classes([IsAuthenticated])` — гость получает 403;
* для POST срабатывает CSRF-защита Django (сессионная аутентификация).

**Что показать:** положить 2 разных сорта в корзину, ввести адрес, оформить,
затем открыть `/orders/` и показать сохранённый заказ с суммой.

---

## 5. Шаг 4. Поиск

**Что сказать:** «Поиск реализован через `SearchFilter` из DRF — ищем по названию,
описанию и степени обжарки».

[`shop/views.py`](shop/views.py):

```python
class CoffeeViewSet(viewsets.ReadOnlyModelViewSet):
    """Каталог кофе: доступен всем, включая гостя."""
    queryset = Coffee.objects.select_related("category").order_by("-created_at")
    serializer_class = CoffeeSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "description", "roast_level"]
    ordering_fields = ["price", "created_at"]
    ordering = ["-created_at"]
```

Клиент (Vue) отправляет параметр `search` при вводе:

```javascript
async fetchCoffees() {
    const { data } = await axios.get('/api/coffees/', {
        params: { search: this.search, ordering: this.ordering }
    });
    this.coffees = data;
}
```

Пример запроса: `GET /api/coffees/?search=Arabica` → возвращает только сорта
Arabica. **Что показать:** ввести «Arabica» в поле поиска — список сокращается.

---

## 6. Шаг 5. Фильтрация (выборка) и сортировка

**Что сказать:** «Сортировка — через `OrderingFilter`; неактивных товаров в
каталоге нет; для выбора категории есть фильтр по `category`».

Серверная часть — та же [`CoffeeViewSet`](shop/views.py):

```python
filter_backends = [filters.SearchFilter, filters.OrderingFilter]
ordering_fields = ["price", "created_at"]     # разрешённые поля сортировки
ordering = ["-created_at"]                    # по умолчанию — новинки
```

Клиентский селект сортировки:

```html
<select v-model="ordering" @change="fetchCoffees" class="form-select">
    <option value="-created_at">Сначала новинки</option>
    <option value="price">Цена: по возрастанию</option>
    <option value="-price">Цена: по убыванию</option>
</select>
```

Примеры: `GET /api/coffees/?ordering=price` (дешёвые первыми),
`GET /api/coffees/?ordering=-price` (дорогие первыми).

Оптимизация выборки (нет N+1): `select_related("category")` подтягивает категорию
одним SQL-запросом — это проверяется автотестом `assertNumQueries(1)`.

**Что показать:** переключить сортировку и показать изменение порядка карточек.

---

## 7. Шаг 6. Страница заказов

[`shop/views.py`](shop/views.py):

```python
@login_required
def orders(request):
    """Страница «Мои заказы»: пользователь видит свои, администратор — все."""
    queryset = (Order.objects.select_related("user")
                .prefetch_related("items__coffee")
                .order_by("-created_at"))
    if not request.user.is_staff:
        queryset = queryset.filter(user=request.user)      # только свои
    return render(request, "orders.html", {"orders": queryset})
```

Шаблон [`templates/orders.html`](templates/orders.html) выводит карточки заказов:
номер, дату, адрес, состав (`{% for item in order.items.all %}`), статус
(«В обработке»/«Выполнен») и сумму; для администратора дополнительно логин
покупателя.

**Что показать:** `/orders/` гостем (редирект на вход), пользователем (только свои),
администратором (все заказы).

---

## 8. Шаг 7. Функционал администратора: админка и выгрузка XLSX

**Что сказать:** «Администратор управляет товарами/заказами/отзывами через
встроенную админку и может выгружать отчёт в XLSX, выбирая таблицу и поля».

### 8.1. Админка

[`shop/admin.py`](shop/admin.py):

```python
@admin.register(Coffee)
class CoffeeAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "roast_level", "created_at")
    list_filter = ("category", "roast_level")
    search_fields = ("name", "description")
    change_list_template = "admin/coffee_changelist.html"   # кнопка «Экспорт в XLSX»

    def get_urls(self):
        """Регистрируем собственный URL админки для экспорта."""
        custom_urls = [
            path("export-xlsx/",
                 self.admin_site.admin_view(self.export_xlsx_view),
                 name="export_xlsx"),
        ]
        return custom_urls + super().get_urls()
```

### 8.2. Форма выбора таблицы и полей

```python
EXPORT_MODELS = {
    "coffee": ("Товары (Кофе)", Coffee),
    "order": ("Заказы", Order),
    "category": ("Категории", Category),
}


class ExportForm(forms.Form):
    """Форма выбора таблицы и полей для выгрузки в XLSX."""
    model_name = forms.ChoiceField(
        choices=[(key, value[0]) for key, value in EXPORT_MODELS.items()],
        label="Выберите таблицу")
    fields = forms.CharField(
        label="Поля для выгрузки",
        help_text="Укажите поля через запятую (например: id, name, price, created_at)")

    def clean(self):
        """Разрешаем выгружать только реальные поля выбранной модели."""
        cleaned = super().clean()
        model_name, raw_fields = cleaned.get("model_name"), cleaned.get("fields")
        if not model_name or not raw_fields:
            return cleaned
        model = EXPORT_MODELS[model_name][1]
        allowed = {field.name for field in model._meta.fields}
        fields = [f.strip() for f in raw_fields.split(",") if f.strip()]
        if not fields:
            raise forms.ValidationError("Укажите хотя бы одно поле.")
        invalid = [f for f in fields if f not in allowed]
        if invalid:
            raise forms.ValidationError(f"Недопустимые поля: {', '.join(invalid)}.")
        cleaned["fields_list"] = fields
        return cleaned
```

### 8.3. Генерация XLSX

```python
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
            worksheet.append(selected_fields)                 # заголовки

            for obj in model_class.objects.all():
                worksheet.append([self._prepare_value(getattr(obj, field, ""))
                                  for field in selected_fields])

            response = HttpResponse(content_type=(
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
            response["Content-Disposition"] = f'attachment; filename="{model_key}_report.xlsx"'
            workbook.save(response)
            return response
    else:
        form = ExportForm()
    return render(request, "admin/export_form.html", {"form": form})
```

Приведение значений (openpyxl не пишет Decimal как есть и не любит tz-aware даты):

```python
@staticmethod
def _prepare_value(value):
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return str(value)                     # цена строкой: "650.00"
    if isinstance(value, datetime) and timezone.is_aware(value):
        return timezone.localtime(value).replace(tzinfo=None)
    if isinstance(value, (int, float, str, datetime, bool)):
        return value
    return str(value)                         # связанные объекты, файлы
```

Шаблоны: [`templates/admin/coffee_changelist.html`](templates/admin/coffee_changelist.html)
(кнопка «Экспорт в XLSX») и
[`templates/admin/export_form.html`](templates/admin/export_form.html) (форма выбора).

**Что показать:** админка → «Кофе» → «Экспорт в XLSX» → таблица `coffee`,
поля `id, name, price` → скачать файл и открыть его (2–3 колонки, только выбранные поля).

---

## 9. Шаг 8. Безопасность

| Что | Как реализовано | Где в коде |
|---|---|---|
| SQL-инъекции | только ORM, нет `raw()`/`extra()` | все запросы `Coffee.objects...` |
| Подмена полей отчёта | сверка с `model._meta.fields` | `ExportForm.clean()` |
| XSS | Vue экранирует `{{ }}`, `v-html` не используется; шаблоны Django автоэкранируют | `templates/index.html`, `templates/admin/*` |
| CSRF | POST защищены токеном, Axios шлёт `X-CSRFToken` | `settings.py`, `index.html` |
| Пароли | хеш PBKDF2 (`set_password`) | `UserCreationForm`, `createsuperuser` |
| Права | `@permission_classes([IsAuthenticated])`, `@login_required`, `is_staff` | `shop/views.py` |

---

## 10. Шаг 9. Автоматические тесты: как устроены и как запускаются

**Что сказать:** «Тесты написаны на встроенном `unittest` Django
(`django.test.TestCase`), лежат в папке `tests/`, запускаются командой
`python manage.py test tests`».

### 10.1. Запуск

```bash
# внутри Docker (используется PostgreSQL)
docker-compose exec web python manage.py test tests -v 2

# отдельный модуль
docker-compose exec web python manage.py test tests.test_order_and_api

# локально
python manage.py test tests -v 2
```

Результат: **45 тестов, OK**.

### 10.2. Структура и что проверяет каждый модуль

| Файл | Что проверяет |
|---|---|
| `tests/test_models.py` | создание моделей, связи FK, автозаполнение `created_at`/`updated_at`, уникальность `slug`, `full_clean()`, каскад |
| `tests/test_forms.py` | `ExportForm`, `UserCreationForm`, `AuthenticationForm` (валидные и невалидные данные) |
| `tests/test_views_and_auth.py` | статусы 200/302/403/404 для гостя/пользователя/админа, редиректы, регистрация, страница `/orders/` |
| `tests/test_order_and_api.py` | полный цикл заказа, изменение `count()`, `total_price`, поиск, сортировка, N+1 |
| `tests/test_admin_xlsx.py` | выгрузка XLSX, заголовки/значения, запрет недопустимых полей |
| `tests/test_security.py` | хеш пароля, SQL-инъекции, XSS |

### 10.3. Как выглядит тест (примеры)

Модели — [`tests/test_models.py`](tests/test_models.py):

```python
def test_abstract_timestamps_auto_fill(self):
    self.assertIsNotNone(self.coffee.created_at)
    old_updated = self.coffee.updated_at
    time.sleep(0.01)
    self.coffee.price = Decimal("1300.00")
    self.coffee.save()
    self.coffee.refresh_from_db()
    self.assertGreater(self.coffee.updated_at, old_updated)


def test_unique_slug_constraint(self):
    with self.assertRaises(IntegrityError):
        Category.objects.create(name="Другая категория", slug="beans")
```

Интеграционный тест заказа — [`tests/test_order_and_api.py`](tests/test_order_and_api.py):

```python
def test_full_order_lifecycle(self):
    self.client.login(username="customer", password="CustomerPass123!")
    payload = {"address": "г. Санкт-Петербург, Невский пр., 10",
               "items": [{"id": self.c1.id, "quantity": 2},
                         {"id": self.c2.id, "quantity": 1}]}
    response = self.client.post("/api/orders/create/",
                                data=json.dumps(payload),
                                content_type="application/json")
    self.assertEqual(response.status_code, 200)
    self.assertEqual(Order.objects.count(), 1)          # изменение состояния БД
    self.assertEqual(OrderItem.objects.count(), 2)
    order = Order.objects.latest("id")
    self.assertEqual(order.total_price, Decimal("3700.00"))
```

Производительность (нет N+1):

```python
def test_no_n_plus_one_queries(self):
    with self.assertNumQueries(1):
        response = self.client.get("/api/coffees/")
        self.assertEqual(response.status_code, 200)
```

Выгрузка XLSX — [`tests/test_admin_xlsx.py`](tests/test_admin_xlsx.py):

```python
def test_xlsx_export_selected_columns_and_data(self):
    self.client.login(username="admin", password="AdminPassword123!")
    response = self.client.post("/admin/shop/coffee/export-xlsx/",
                                {"model_name": "coffee", "fields": "name, price"})
    self.assertEqual(response.status_code, 200)
    wb = openpyxl.load_workbook(BytesIO(response.content))
    rows = list(wb.active.iter_rows(values_only=True))
    self.assertEqual(rows[0], ("name", "price"))                 # только выбранные поля
    self.assertEqual(rows[1], ("Эспрессо Классик", "650.00"))
```

Безопасность — [`tests/test_security.py`](tests/test_security.py):

```python
def test_password_is_hashed_in_db(self):
    self.user.refresh_from_db()
    self.assertNotEqual(self.user.password, self.raw_password)
    self.assertTrue(self.user.password.startswith("pbkdf2_sha256$"))
    self.assertTrue(self.user.check_password(self.raw_password))


def test_sql_injection_protection_in_search(self):
    malicious_query = "' OR 1=1; DROP TABLE shop_coffee; --"
    response = self.client.get(f"/api/coffees/?search={malicious_query}")
    self.assertEqual(response.status_code, 200)
    self.assertEqual(len(response.json()), 0)     # инъекция не сработала
    self.assertEqual(Coffee.objects.count(), 1)   # таблица цела
```

### 10.4. Как это работает внутри

* `django.test.TestCase` перед каждым тестом создаёт отдельную тестовую БД
  (`test_coffee_db`) и выполняет миграции, а после теста откатывает транзакцию —
  поэтому тесты не портят рабочие данные;
* `self.client` — тестовый HTTP-клиент: можно вызывать любые URL и проверять
  статусы и содержимое ответа;
* `self.client.login(...)` — вход по логину/паролю (проверка ролей);
* `assertContains` / `assertNotContains` — проверка HTML-содержимого;
* `assertNumQueries` — подсчёт SQL-запросов (борьба с N+1);
* `openpyxl.load_workbook(BytesIO(...))` — разбор сгенерированного XLSX прямо из
  ответа, без сохранения на диск.

Покрытие (отчёт в [`TESTING.md`](TESTING.md)): **97 %** backend-кода;
`shop/views.py`, `shop/models.py`, `shop/serializers.py` — 100 %.

**Что показать на защите:** запустить `docker-compose exec web python manage.py test tests -v 2`
и показать `Ran 45 tests ... OK`, затем открыть `TESTING.md` с чек-листом и покрытием.

---

## 11. Шаг 10. Docker и медиа

[`docker-compose.yml`](docker-compose.yml): сервис `db` (postgres:15, healthcheck,
volume `postgres_data`) и сервис `web` (сборка из [`Dockerfile`](Dockerfile),
порт 8000, `./media:/app/media`).

```yaml
services:
  db:
    image: postgres:15
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U coffee_user -d coffee_db"]
  web:
    build: .
    command: >
      sh -c "python manage.py migrate &&
             python manage.py runserver 0.0.0.0:8000"
    volumes:
      - .:/app
      - ./media:/app/media
    ports:
      - "8000:8000"
    depends_on:
      db:
        condition: service_healthy
```

Медиа: картинки товаров загружаются через админку в `media/coffee_images/`,
отдаются Django при `DEBUG=1` (`MEDIA_URL = "/media/"`), в каталоге выводятся
через `<img :src="coffee.image">`, при отсутствии фото — заглушка «☕».

---

## 12. Ответы на частые вопросы преподавателя

| Вопрос | Ответ |
|---|---|
| Где защита от SQL-инъекций? | Только Django ORM, ни одного `raw()`/`extra()`; в тестах есть попытка инъекции через `?search=`. |
| Где защита от XSS? | Vue экранирует вывод через `{{ }}`, `v-html` не используется; шаблоны Django автоэкранируют; тест с `<script>`. |
| Как хранятся пароли? | Стандартный хеш Django PBKDF2 (`pbkdf2_sha256$`), проверяется тестом. |
| Почему сумма заказа считается на сервере? | Клиенту доверять нельзя: цены берутся из БД, итог считает `create_order`. |
| Что если товар удалён/не существует? | `Coffee.DoesNotExist` → ответ 400 «Товар не найден», заказ не создаётся. |
| Почему заказ создаётся в транзакции? | Чтобы не было «полузаказов»: либо заказ + все позиции, либо ничего. |
| Как обеспечили отсутствие N+1? | `select_related("category")` в каталоге и `prefetch_related("items__coffee")` в заказах; проверяется `assertNumQueries`. |
| Что делает `ExportForm.clean()`? | Проверяет, что выбранные поля реально существуют у модели — нельзя выгрузить произвольные атрибуты. |
| Почему в отчёте цена строкой? | Чтобы сохранить точность `"650.00"`; числовые поля пишутся как числа. |
| Почему `/orders/` для гостя даёт 302? | Декоратор `@login_required` перенаправляет на `/accounts/login/?next=/orders/`. |
| Как воспроизвести проект? | `docker-compose up --build -d`, затем `migrate`, `loaddata demo`, `createsuperuser`. |

---

## 13. Соответствие требованиям ТЗ

| Требование | Где реализовано |
|---|---|
| ≥3 связанных таблицы | `Category`, `Coffee`, `Order`, `OrderItem` (4 таблицы) |
| Общие поля `created_at`/`updated_at` в абстрактной модели | `TimeStampedModel` |
| Гостевой вход | каталог доступен без авторизации (`AllowAny`) |
| Зарегистрированный пользователь | оформление заказа, свои заказы, отзывы/страница заказов |
| Администратор | `/admin/`, выгрузка XLSX |
| Основная услуга — оформление заказа | `POST /api/orders/create/`, страница `/orders/` |
| Поиск | `SearchFilter`, `?search=` |
| Фильтрация (выборка, сортировка) | `OrderingFilter`, `?ordering=` |
| Выгрузка отчёта XLSX с выбором таблиц и полей | `ExportForm` + `export_xlsx_view` |
| Адаптивность под 3 устройства | сетка Bootstrap `col-12 / col-md-6 / col-lg-4` |
| Docker | `Dockerfile`, `docker-compose.yml`, volume для media |
| Медиа отображаются | `MEDIA_URL`, volume `./media:/app/media` |
| Пароли в зашифрованном виде | хеширование PBKDF2 |
| SQL-инъекции / XSS | ORM + экранирование Vue/Django |
| Комментарии в коде | все модули снабжены комментариями на русском |
| Несколько коммитов | серия осмысленных коммитов с понятными сообщениями |
| Папка `tests/` | 6 модулей, 45 тестов |
| `README.md` с запуском тестов | раздел «Запуск тестов» |
| Чек-лист и отчёт о покрытии | `TESTING.md` |

---

## 14. Итоговая последовательность защиты (кратко)

1. Запустить стек, показать каталог и сортировку/поиск (разделы 5–6).
2. Показать гостя: оформление недоступно, появляется предупреждение (раздел 3).
3. Зарегистрироваться, оформить заказ, показать запись в БД через `/orders/` (раздел 4).
4. Войти админом: показать `/orders/` со всеми заказами и админку (разделы 3, 7).
5. Показать выгрузку XLSX с выбором таблицы и полей (раздел 8).
6. Открыть код `create_order`, `CoffeeViewSet`, `ExportForm` — объяснить логику (разделы 4, 5, 8).
7. Запустить `python manage.py test tests -v 2`, показать `OK` и `TESTING.md` (раздел 10).
8. Завершить Docker-конфигом и таблицей соответствия ТЗ (разделы 11, 13).
