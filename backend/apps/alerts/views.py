import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.opportunities.models import Category
from .models import Subscription


class Preferences(serializers.Serializer):
    enabled = serializers.BooleanField()
    categories = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all(), many=True)
    locations = serializers.ListField(child=serializers.CharField(max_length=160), max_length=30)
    next_due = serializers.DateTimeField(read_only=True)

    def validate(self, data):
        if data["enabled"] and not (data["categories"] or data["locations"]):
            raise serializers.ValidationError("Choose at least one category or location for your digest.")
        return data


def disable(sub):
    sub.enabled = False
    sub.unsubscribe_key = uuid.uuid4()
    sub.save(update_fields=["enabled", "unsubscribe_key"])
    sub.deliveries.filter(status="pending").delete()


@method_decorator(never_cache, name="dispatch")
class MyAlerts(APIView):
    def get(self, request):
        sub, _ = Subscription.objects.get_or_create(owner=request.user)
        return Response(Preferences(sub).data)

    @transaction.atomic
    def put(self, request):
        form = Preferences(data=request.data)
        form.is_valid(raise_exception=True)
        sub, _ = Subscription.objects.select_for_update().get_or_create(owner=request.user)
        data = form.validated_data
        if not data["enabled"]:
            disable(sub)
        else:
            changed = (not sub.enabled or set(sub.categories.values_list("id", flat=True)) != {c.pk for c in data["categories"]}
                       or sub.locations != data["locations"])
            if changed:
                sub.since = timezone.now()
                sub.next_due = sub.since + timedelta(days=1)
            sub.enabled = True
        sub.locations = data["locations"]
        sub.save()
        sub.categories.set(data["categories"])
        return Response(Preferences(sub).data)


class Unsubscribe(APIView):
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        try:
            key = uuid.UUID(str(request.data.get("key", "")))
        except ValueError:
            raise serializers.ValidationError("Invalid unsubscribe link.")
        sub = Subscription.objects.select_for_update().filter(unsubscribe_key=key, enabled=True).first()
        if sub:
            disable(sub)
            return Response({"detail": "You have been unsubscribed from MISALA email alerts."})
        return Response({"detail": "This subscription link is no longer active."})
