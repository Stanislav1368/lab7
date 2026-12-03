"""Тесты форм: ExportForm, UserCreationForm, AuthenticationForm."""
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.test import TestCase

from shop.admin import ExportForm


class FormsTestCase(TestCase):
    def test_export_form_valid(self):
        form = ExportForm(data={"model_name": "coffee", "fields": "id, name, price"})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["fields_list"], ["id", "name", "price"])

    def test_export_form_invalid(self):
        form = ExportForm(data={"model_name": "non_existent_table", "fields": ""})
        self.assertFalse(form.is_valid())
        self.assertIn("model_name", form.errors)
        self.assertIn("fields", form.errors)

    def test_export_form_rejects_unknown_fields(self):
        # Нельзя выгрузить поля, которых нет у модели
        form = ExportForm(data={"model_name": "coffee", "fields": "id, password"})
        self.assertFalse(form.is_valid())
        self.assertIn("Недопустимые поля", str(form.errors))

    def test_user_registration_form(self):
        valid_form = UserCreationForm(
            data={
                "username": "new_coffee_lover",
                "password1": "ComplexPass987!",
                "password2": "ComplexPass987!",
            }
        )
        self.assertTrue(valid_form.is_valid(), valid_form.errors)

        invalid_form = UserCreationForm(
            data={
                "username": "new_coffee_lover",
                "password1": "ComplexPass987!",
                "password2": "MismatchPass111!",
            }
        )
        self.assertFalse(invalid_form.is_valid())
        self.assertIn("password2", invalid_form.errors)

    def test_user_registration_form_short_password(self):
        form = UserCreationForm(
            data={"username": "shorty", "password1": "123", "password2": "123"}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_authentication_form(self):
        User.objects.create_user(username="testuser", password="TestPassword123!")

        valid_login = AuthenticationForm(
            data={"username": "testuser", "password": "TestPassword123!"}
        )
        self.assertTrue(valid_login.is_valid(), valid_login.errors)

        invalid_login = AuthenticationForm(
            data={"username": "testuser", "password": "WrongPassword"}
        )
        self.assertFalse(invalid_login.is_valid())
