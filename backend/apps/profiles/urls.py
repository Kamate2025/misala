from django.urls import path
from .views import MyDocument, MyProfile, Upload

urlpatterns = [
    path("profile/", MyProfile.as_view()),
    path("profile/documents/", Upload.as_view()),
    path("profile/documents/<uuid:pk>/", MyDocument.as_view()),
]
