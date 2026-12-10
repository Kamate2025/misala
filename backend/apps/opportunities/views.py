from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import generics, permissions
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Opportunity, Source
from .serializers import CategorySerializer, EditorialSerializer, PublicOpportunitySerializer, SourceSerializer


class CatalogueAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.has_perm("opportunities.manage_catalogue")


class CataloguePages(PageNumberPagination):
    page_size = 12


class Categories(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CategorySerializer
    queryset = Category.objects.all()


@method_decorator(never_cache, name="dispatch")
class PublicList(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicOpportunitySerializer
    pagination_class = CataloguePages

    def get_queryset(self):
        params = self.request.query_params
        rows = Opportunity.objects.public().select_related("category")
        category = params.get("category")
        if category:
            if not category.isascii() or not category.isdigit() or len(category) > 18:
                return rows.none()
            rows = rows.filter(category_id=int(category))
        if term := params.get("search", "").strip():
            rows = rows.filter(Q(title__icontains=term) | Q(organization__icontains=term) |
                               Q(description__icontains=term))
        if location := params.get("location", "").strip():
            rows = rows.filter(location__icontains=location)
        return rows


@method_decorator(never_cache, name="dispatch")
class PublicDetail(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicOpportunitySerializer

    def get_queryset(self):
        return Opportunity.objects.public().select_related("category")


class CategoryManagement(generics.ListCreateAPIView):
    permission_classes = [CatalogueAccess]
    serializer_class = CategorySerializer
    queryset = Category.objects.all()


class SourceManagement(generics.ListCreateAPIView):
    permission_classes = [CatalogueAccess]
    serializer_class = SourceSerializer
    queryset = Source.objects.all()


class SourceDetail(generics.RetrieveUpdateAPIView):
    permission_classes = [CatalogueAccess]
    serializer_class = SourceSerializer
    queryset = Source.objects.all()


@method_decorator(never_cache, name="dispatch")
class EditorialList(generics.ListCreateAPIView):
    permission_classes = [CatalogueAccess]
    serializer_class = EditorialSerializer
    pagination_class = CataloguePages

    def get_queryset(self):
        rows = Opportunity.objects.select_related("category", "source", "reviewed_by")
        status = self.request.query_params.get("status")
        return rows.filter(status=status) if status else rows


@method_decorator(never_cache, name="dispatch")
class EditorialDetail(generics.RetrieveUpdateAPIView):
    permission_classes = [CatalogueAccess]
    serializer_class = EditorialSerializer
    queryset = Opportunity.objects.select_related("category", "source", "reviewed_by")

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        item = get_object_or_404(Opportunity.objects.select_for_update(), pk=kwargs["pk"])
        if item.status != Opportunity.Status.DRAFT:
            return Response({"detail": "Return this listing to draft before editing."}, status=409)
        serializer = self.get_serializer(item, data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)
        serializer.save(import_managed=False)
        return Response(serializer.data)


class Moderation(APIView):
    permission_classes = [CatalogueAccess]

    @transaction.atomic
    def post(self, request, pk, action):
        item = get_object_or_404(Opportunity.objects.select_for_update(), pk=pk)
        if item.source_id:
            item.source = Source.objects.select_for_update().get(pk=item.source_id)
        try:
            item.moderate(action, request.user)
        except ValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=409)
        return Response(EditorialSerializer(item).data)
