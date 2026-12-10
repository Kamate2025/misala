from django.urls import path

from . import views
from .import_views import SourceRuns

urlpatterns = [
    path("categories/", views.Categories.as_view()),
    path("opportunities/", views.PublicList.as_view()),
    path("opportunities/<int:pk>/", views.PublicDetail.as_view()),
    path("manage/categories/", views.CategoryManagement.as_view()),
    path("manage/sources/", views.SourceManagement.as_view()),
    path("manage/sources/<int:pk>/runs/", SourceRuns.as_view()),
    path("manage/sources/<int:pk>/", views.SourceDetail.as_view()),
    path("manage/opportunities/", views.EditorialList.as_view()),
    path("manage/opportunities/<int:pk>/", views.EditorialDetail.as_view()),
    path("manage/opportunities/<int:pk>/<slug:action>/", views.Moderation.as_view()),
]
