from decimal import Decimal

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import filters, permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import Coffee, Order, OrderItem
from .serializers import CoffeeSerializer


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


@ensure_csrf_cookie
def index(request):
    """Главная страница с каталогом на Vue 3.

    ensure_csrf_cookie гарантирует, что Axios сможет прочитать csrftoken
    из cookie и отправить его в заголовке X-CSRFToken при оформлении заказа.
    """
    # Состояние авторизации передаём во Vue через json_script,
    # чтобы не смешивать синтаксис шаблонов Django и Vue.
    auth_state = {
        "authenticated": request.user.is_authenticated,
        "is_staff": request.user.is_staff,
        "username": request.user.username if request.user.is_authenticated else "",
        "login_url": reverse("login"),
        "register_url": reverse("register"),
    }
    return render(request, "index.html", {"auth_state": auth_state})


@login_required
def orders(request):
    """Страница «Мои заказы».

    Пользователь видит только свои заказы, администратор — все.
    select_related/prefetch_related убирают проблему N+1 запросов.
    """
    queryset = (
        Order.objects.select_related("user")
        .prefetch_related("items__coffee")
        .order_by("-created_at")
    )
    if not request.user.is_staff:
        queryset = queryset.filter(user=request.user)

    return render(request, "orders.html", {"orders": queryset})


def register(request):
    """Регистрация нового пользователя через стандартную UserCreationForm."""
    if request.user.is_authenticated:
        return redirect("index")

    if request.method == "POST":
        form = BootstrapUserCreationForm(request.POST)
        if form.is_valid():
            # Пароль хэшируется стандартным механизмом Django (PBKDF2).
            user = form.save()
            login(request, user)
            return redirect("index")
    else:
        form = BootstrapUserCreationForm()

    return render(request, "registration/register.html", {"form": form})


class CoffeeViewSet(viewsets.ReadOnlyModelViewSet):
    """Каталог кофе: доступен всем, включая гостя.

    Поиск:      /api/coffees/?search=арабика
    Сортировка: /api/coffees/?ordering=price или -price, -created_at
    """

    queryset = Coffee.objects.select_related("category").order_by("-created_at")
    serializer_class = CoffeeSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "description", "roast_level"]
    ordering_fields = ["price", "created_at"]
    ordering = ["-created_at"]


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def create_order(request):
    """Оформление заказа — основная услуга приложения.

    Доступно только авторизованным пользователям. Все позиции проверяются
    до создания заказа, сумма считается на сервере по актуальным ценам.
    """
    items = request.data.get("items") or []
    address = (request.data.get("address") or "").strip()

    if not address:
        return Response({"detail": "Укажите адрес доставки."}, status=400)
    if not items:
        return Response({"detail": "Корзина пуста."}, status=400)

    # Сначала валидируем весь список, чтобы не создать заказ с ошибкой.
    validated_items = []
    for item in items:
        try:
            quantity = int(item.get("quantity", 1))
        except (TypeError, ValueError):
            return Response({"detail": "Некорректное количество товара."}, status=400)

        if quantity < 1:
            return Response(
                {"detail": "Количество должно быть больше нуля."}, status=400
            )

        try:
            coffee = Coffee.objects.get(pk=item.get("id"))
        except (Coffee.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Товар не найден."}, status=400)

        validated_items.append((coffee, quantity))

    # Заказ и позиции создаются в одной транзакции.
    with transaction.atomic():
        order = Order.objects.create(user=request.user, address=address)
        total = Decimal("0")
        for coffee, quantity in validated_items:
            OrderItem.objects.create(order=order, coffee=coffee, quantity=quantity)
            total += coffee.price * quantity
        order.total_price = total
        order.save(update_fields=["total_price", "updated_at"])

    return Response(
        {
            "status": "Заказ оформлен",
            "order_id": order.id,
            "total_price": str(total),
        }
    )
