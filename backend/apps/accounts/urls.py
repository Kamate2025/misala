from django.urls import path

from . import views

urlpatterns = [
    path("me/", views.current_user),
    path("register/", views.register),
    path("challenge/", views.challenge),
    path("login/", views.sign_in),
    path("logout/", views.sign_out),
    path("forgot-password/", views.forgot_password),
    path("reset-password/", views.reset_password),
]
