from django.contrib.auth import get_user_model, password_validation
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import UserProfile

User = get_user_model()

class UserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "full_name", "account_type", "phone_number", "phone_verified", "email_verified", "date_joined")
        read_only_fields = fields

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    accepted_terms = serializers.BooleanField(write_only=True)

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "phone_number", "account_type", "password", "password_confirm", "accepted_terms")

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        if not attrs.get("accepted_terms"):
            raise serializers.ValidationError({"accepted_terms": "You must accept the Terms and Privacy Policy."})
        password_validation.validate_password(attrs["password"])
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop("password_confirm")
        validated_data.pop("accepted_terms")
        password = validated_data.pop("password")
        user = User.objects.create_user(password=password, **validated_data)
        UserProfile.objects.create(user=user, display_name=user.full_name)
        try:  # record consent to the current Terms and Privacy Policy (Stage 7)
            from apps.administration.models import ConsentRecord, PolicyDocument
            from apps.administration.services.audit import client_ip
            ip = client_ip(self.context.get("request"))
            with transaction.atomic():  # savepoint: a failure here never spoils the sign-up
                for kind in ("terms", "privacy"):
                    doc = PolicyDocument.objects.filter(kind=kind, is_current=True).first()
                    ConsentRecord.objects.create(user=user, policy_kind=kind,
                                                 policy_version=doc.version if doc else "", ip_address=ip)
        except Exception:
            pass
        try:  # welcome message + e-mail confirmation code (Stage 8)
            from apps.communications.services.account_events import on_registered
            with transaction.atomic():
                on_registered(user, ip)
        except Exception:
            pass
        return user

class ESOKONITokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["account_type"] = user.account_type
        token["email"] = user.email
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSummarySerializer(self.user).data
        return data
