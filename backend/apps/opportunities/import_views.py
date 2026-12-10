from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Source
from .serializers import RunSerializer
from .tasks import request_import
from .views import CatalogueAccess


class SourceRuns(APIView):
    permission_classes = [CatalogueAccess]

    def get(self, request, pk):
        source = get_object_or_404(Source, pk=pk)
        return Response({"name": source.name, "runs": RunSerializer(source.runs.all()[:30], many=True).data})

    def post(self, request, pk):
        get_object_or_404(Source, pk=pk)
        try:
            run = request_import(pk)
        except ValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=409)
        return Response(RunSerializer(run).data, status=202)
