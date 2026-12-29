from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from user.models import User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ("id", "username", "email", "password", "is_staff")
        read_only_fields = ("is_staff",)
        extra_kwargs = {
            "email": {
                "validators": [
                    UniqueValidator(
                        queryset=get_user_model().objects.all(),
                        lookup="iexact",
                    )
                ]
            },
            "password": {
                "write_only": True,
                "validators": [validate_password],
                "style": {"input_type": "password"},
            }
        }

    def validate_email(self, value: str) -> str:
        return value.lower()

    def create(self, validated_data: dict) -> User:
        return get_user_model().objects.create_user(**validated_data)

    def update(self, instance: User, validated_data: dict) -> User:
        password = validated_data.pop("password", None)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save()
        return user
