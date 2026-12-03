# ☕ Coffee Shop — интернет-магазин кофе

Учебный веб-проект: интернет-магазин для продажи кофе.
Backend — Django + Django REST Framework, база — PostgreSQL 15,
frontend — Vue 3 (через CDN) + Bootstrap 5, всё упаковано в Docker.

Документация: [`README.md`](README.md) — запуск; [`TESTING.md`](TESTING.md) —
чек-лист ручного тестирования и отчёт о покрытии; [`DEFENSE.md`](DEFENSE.md) —
пошаговое пояснение с кодом для защиты работы.

## Стек

| Слой | Технологии |
|---|---|
| Backend | Django 5, Django REST Framework, openpyxl, Pillow |
| БД | PostgreSQL 15 |
| Frontend | Vue 3 (CDN), Axios, Bootstrap 5 |
| Инфраструктура | Docker, docker-compose |

## Структура проекта

```
coffee_shop/
├── docker-compose.yml      # контейнеры web (Django) и db (PostgreSQL)
├── Dockerfile
├── requirements.txt
├── manage.py
├── media/                  # загруженные фото кофе (volume)
│   └── coffee_images/
├── core/                   # настройки проекта
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── shop/                   # приложение магазина
│   ├── models.py           # Category, Coffee, Order, OrderItem
│   ├── serializers.py      # сериализатор каталога
│   ├── views.py            # API каталога, заказ, регистрация
│   ├── urls.py
│   └── admin.py            # админка + выгрузка отчётов в XLSX
├── tests/                  # автоматические тесты (unittest / django.test)
│   ├── test_models.py          # модели, связи, timestamps, валидация
│   ├── test_forms.py           # ExportForm, регистрация, логин
│   ├── test_views_and_auth.py  # HTTP-статусы, права ролей, редиректы
│   ├── test_order_and_api.py   # цикл заказа, поиск/сортировка, N+1
│   ├── test_admin_xlsx.py      # выгрузка и структура XLSX
│   └── test_security.py        # SQL-инъекции, XSS, хеши паролей
└── templates/
    ├── index.html          # каталог на Vue 3
    ├── orders.html         # список заказов пользователя/администратора
    ├── 404.html            # кастомная страница 404 (DEBUG=False)
    ├── registration/       # login.html, register.html
    └── admin/              # coffee_changelist.html, export_form.html
```

## Запуск

```bash
docker-compose up --build
```

После сборки:

| Что | URL |
|---|---|
| Магазин (каталог) | http://localhost:8000/ |
| Админ-панель | http://localhost:8000/admin/ |
| API каталога | http://localhost:8000/api/coffees/ |

### Суперпользователь (администратор)

```bash
docker-compose exec web python manage.py createsuperuser
```

## Функционал

### Роли

* **Гость** — видит каталог, работает поиск и сортировка; при попытке оформить
  заказ видит предупреждение о необходимости входа.
* **Зарегистрированный пользователь** — может войти, собрать корзину и оформить заказ.
* **Администратор** (`is_staff`) — доступ к `/admin/`, управление товарами,
  заказами и выгрузке отчётов.

### Регистрация и авторизация

* `/accounts/register/` — регистрация через стандартную `UserCreationForm`
  (пароли хэшируются механизмом Django, в БД хранится только хэш);
* `/accounts/login/` — вход;
* `/accounts/logout/` — выход (POST-запрос, защита от CSRF).

### Основная услуга — оформление заказа

Корзина собирается на клиенте, при оформлении Vue отправляет
`POST /api/orders/create/` с адресом и списком позиций. Заказ и его позиции
создаются в одной транзакции, сумма считается на сервере по актуальным ценам.
Эндпоинт доступен только авторизованным пользователям.

### Просмотр заказов

Страница **`/orders/`** показывает оформленные заказы: обычный пользователь
видит только свои, администратор — заказы всех покупателей (с указанием логина).
Для каждого заказа выводятся номер, дата, адрес доставки, состав (товар и
количество), статус и итоговая сумма. Гость перенаправляется на страницу входа.
Ссылка «Мои заказы» / «Все заказы» есть в шапке каталога.

### Поиск, фильтрация и сортировка

`GET /api/coffees/?search=<текст>&ordering=<поле>`:

* поиск по названию, описанию и степени обжарки (DRF `SearchFilter`);
* сортировка по `price`, `-price`, `created_at`, `-created_at` (DRF `OrderingFilter`).

### Выгрузка отчёта в XLSX (админ-панель)

1. Войти в `/admin/`, открыть раздел **Кофе**.
2. Нажать кнопку **«Экспорт в XLSX»** (справа сверху).
3. Выбрать таблицу (`Товары (Кофе)`, `Заказы`, `Категории`).
4. Перечислить нужные поля через запятую, например: `id, name, price, created_at`.
5. Нажать «Скачать XLSX» — файл отдаётся с типом
   `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`.

Поля проверяются по списку полей модели: нельзя выгрузить произвольные атрибуты.

## Тестовые данные

Демонстрационные данные (3 категории и 6 сортов кофе) лежат в фикстуре
`shop/fixtures/demo.json` и загружаются по желанию:

```bash
docker-compose exec web python manage.py loaddata demo
```

Фотографии добавляются через админ-панель — они сохраняются в `media/coffee_images/`.

## Безопасность

* **SQL-инъекции** — используется только Django ORM, сырых SQL-запросов нет.
* **XSS** — Vue экранирует вывод через `{{ }}`, `v-html` не используется;
  шаблоны Django экранируют данные автоматически.
* **Пароли** — стандартное хэширование Django (PBKDF2).
* **CSRF** — POST-запросы защищены токеном (`CSRF_COOKIE_HTTPONLY = False`,
  Axios отправляет заголовок `X-CSRFToken`).

## Адаптивность

Верстка построена на сетке Bootstrap: `col-12` (смартфон), `col-md-6`
(планшет), `col-lg-4` (десктоп). Страницы входа и регистрации также адаптивны.

## Запуск тестов

Автотесты написаны на встроенном `unittest` Django (`django.test.TestCase`)
и лежат в директории [`tests/`](tests). Результаты ручной проверки — в
[`TESTING.md`](TESTING.md).

```bash
# внутри Docker-контейнера
docker-compose exec web python manage.py test tests -v 2

# локально (при доступном PostgreSQL из docker-compose)
python manage.py test tests -v 2

# отдельный модуль
python manage.py test tests.test_order_and_api
```

## Полезные команды

```bash
docker-compose up --build         # сборка и запуск
docker-compose down               # остановка
docker-compose down -v            # остановка + удаление БД
docker-compose exec web python manage.py migrate
docker-compose exec web python manage.py createsuperuser
docker-compose exec web python manage.py loaddata demo
docker-compose exec web python manage.py test tests
```

## Если изменения не подхватились

Django dev-сервер перезагружается автоматически, но в Docker на Windows
изменения в примонтированных файлах иногда не отслеживаются (например, после
правки `urls.py` появляется ошибка `NoReverseMatch`). В этом случае достаточно
перезапустить контейнер:

```bash
docker-compose restart web
```
