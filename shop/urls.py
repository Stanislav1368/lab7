from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CoffeeViewSet, create_order

router = DefaultRouter()
router.register("coffees", CoffeeViewSet, basename="coffee")

urlpatterns = [
    # /api/coffees/ и /api/coffees/<id>/
    path("", include(router.urls)),
    # Оформление заказа (только авторизованные)
    path("orders/create/", create_order, name="create_order"),
]
