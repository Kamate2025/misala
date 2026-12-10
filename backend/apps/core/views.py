from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Report application liveness independently of the catalogue database."""
    return Response({"status": "ok", "service": "misala-backend"})


@api_view(["GET"])
@permission_classes([AllowAny])
def homepage_stats(request):
    """Preserve the welcome page metadata contract and its illustrative stats."""
    data = {
        "platform": "MISALA",
        "tagline": "Your professional operating system for Africa's opportunities.",
        "stats": [
            {"label": "Opportunity types matched", "value": "8+"},
            {"label": "Focus markets", "value": "Uganda & DRC"},
            {"label": "Model", "value": "Portfolio \u2192 AI Match \u2192 Career Growth"},
        ],
    }
    return Response(data)
