import logging
import secrets
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST

from .forms import RegistrationForm
from .models import LoginChallenge, User
from .security import digest, limited


def error(message, status=400):
    return JsonResponse({"detail": message}, status=status)


def csrf_failure(request, reason=""):
    return error("Your security token has changed. Refresh the page and try again.", 403)


def form_errors(form):
    return JsonResponse({"errors": dict(form.errors)}, status=400)


def identity(user):
    return {"email": user.email, "first_name": user.first_name, "last_name": user.last_name,
            "role": user.role, "is_staff": user.is_staff}


@never_cache
@ensure_csrf_cookie
@require_GET
def current_user(request):
    return JsonResponse({"user": identity(request.user) if request.user.is_authenticated else None})


@sensitive_post_parameters()
@require_POST
def register(request):
    form = RegistrationForm(request.POST)
    if not form.is_valid():
        return form_errors(form)
    try:
        with transaction.atomic():
            form.save()
    except IntegrityError:
        return error("An account with this email already exists.")
    return JsonResponse({"detail": "Account created."}, status=201)


def browser_key(request):
    get_token(request)
    return digest("login-challenge", request.META["CSRF_COOKIE"])


@never_cache
@require_GET
def challenge(request):
    if limited(request, "challenge", 120):
        return error("Too many questions requested. Try again in 15 minutes.", 429)
    now = timezone.now()
    LoginChallenge.objects.filter(expires_at__lte=now).delete()
    left, right = (secrets.randbelow(15) + 1 for _ in range(2))
    item = LoginChallenge.objects.create(
        browser=browser_key(request), answer=left + right, expires_at=now + timedelta(minutes=5)
    )
    return JsonResponse({"id": str(item.pk), "question": f"What is {left} + {right}?"})


def consume_challenge(request):
    try:
        key = UUID(request.POST.get("challenge", ""))
    except ValueError:
        return False
    with transaction.atomic():
        item = LoginChallenge.objects.select_for_update().filter(pk=key, browser=browser_key(request)).first()
        if item is None:
            return False
        item.delete()
        return item.expires_at > timezone.now() and str(item.answer) == request.POST.get("answer", "").strip()


@never_cache
@sensitive_post_parameters()
@require_POST
def sign_in(request):
    email = User.objects.normalize_email(request.POST.get("email", ""))
    correct = consume_challenge(request)
    if limited(request, "login", 100, email, 10):
        return error("Too many sign-in attempts. Try again in 15 minutes.", 429)
    if not correct:
        return error("Incorrect or expired arithmetic answer. Answer the new question.")
    user = authenticate(request, username=email, password=request.POST.get("password", ""))
    if user is None:
        return error("Incorrect email or password.")
    login(request, user)
    return JsonResponse({"user": identity(user)})


@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"detail": "Signed out."})


@require_POST
def forgot_password(request):
    email = User.objects.normalize_email(request.POST.get("email", ""))
    if limited(request, "reset", 40, email, 4):
        return error("Too many reset requests. Try again in 15 minutes.", 429)
    user = User.objects.filter(email=email, is_active=True).first()
    if user and user.has_usable_password():
        token = default_token_generator.make_token(user)
        link = f"{settings.PUBLIC_ORIGIN}/reset-password#{user.pk}/{token}"
        try:
            send_mail("Reset your MISALA password",
                      f"Open this link within one hour to choose a new password:\n\n{link}\n",
                      settings.DEFAULT_FROM_EMAIL, [user.email])
        except (OSError, ValueError):
            logging.getLogger(__name__).error("Password reset email delivery failed.")
    return JsonResponse({"detail": "If the address has an account, a reset link will be sent."})


@sensitive_post_parameters()
@require_POST
@transaction.atomic
def reset_password(request):
    if limited(request, "reset-confirm", 40):
        return error("Too many reset attempts. Try again in 15 minutes.", 429)
    user_id = request.POST.get("uid", "")
    user = None
    if user_id.isascii() and user_id.isdigit() and 0 < len(user_id) < 19:
        user = User.objects.select_for_update().filter(pk=int(user_id), is_active=True).first()
    if not user or not default_token_generator.check_token(user, request.POST.get("token", "")):
        return error("This reset link has expired or has already been used.")
    form = SetPasswordForm(user, request.POST)
    if not form.is_valid():
        return form_errors(form)
    form.save()
    return JsonResponse({"detail": "Password updated."})
