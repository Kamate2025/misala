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
    """Return homepage metadata without claiming unsupported platform statistics."""
    data = {
        "platform": "MISALA",
        "tagline": "Discover opportunities, prepare your CV, and receive email alerts.",
        "stats": [],
    }
    return Response(data)
