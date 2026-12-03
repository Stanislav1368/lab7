from rest_framework import serializers

from .models import Coffee


class CoffeeSerializer(serializers.ModelSerializer):
    """Сериализатор товара для каталога."""

    category_name = serializers.CharField(source="category.name", read_only=True)
    image = serializers.SerializerMethodField()

    class Meta:
        model = Coffee
        fields = (
            "id",
            "name",
            "description",
            "price",
            "roast_level",
            "image",
            "category",
            "category_name",
            "created_at",
        )

    def get_image(self, obj):
        # Относительный URL (/media/...) — работает при отдаче страницы самим Django.
        return obj.image.url if obj.image else None
