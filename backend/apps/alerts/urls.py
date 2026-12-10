from django.urls import path
from .views import MyAlerts, Unsubscribe

urlpatterns = [path("alerts/", MyAlerts.as_view()), path("alerts/unsubscribe/", Unsubscribe.as_view())]
