"""Middlewares de sécurité du portfolio.

- SecurityHeadersMiddleware : ajoute CSP et Permissions-Policy sur chaque réponse.
- AdminLoginRateLimitMiddleware : bloque les tentatives de connexion à l'admin
  après plusieurs échecs de mot de passe depuis la même IP (anti brute-force).

Seuls les vrais échecs d'authentification sont comptés, via le signal
`user_login_failed` : l'étape « mot de passe correct, code attendu » du flux 2FA
n'épuise pas la limite. Les codes erronés restent freinés par le throttling
interne des appareils django-otp (délai exponentiel par appareil).
"""
from django.contrib.auth import user_login_failed
from django.core.cache import cache
from django.dispatch import receiver
from django.http import HttpResponse

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; "
    "img-src 'self' data: https://res.cloudinary.com; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)
PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=()"

ADMIN_LOGIN_LIMIT = 5
ADMIN_LOGIN_WINDOW = 3600  # secondes
ADMIN_LOGIN_PATH = "/admin/login/"

ADMIN_RESET_LIMIT = 5
ADMIN_RESET_WINDOW = 3600  # secondes
ADMIN_RESET_PATH = "/admin/password_reset/"
ADMIN_RESET_DIRECT_PATH = "/admin/password_reset/direct/"


def client_ip(request):
    # Cloudflare (devant Render) fournit l'IP réelle dans ces en-têtes ; le
    # client ne peut pas les falsifier. À défaut, la dernière valeur de
    # X-Forwarded-For est celle ajoutée par le proxy de confiance : les
    # valeurs précédentes peuvent venir du client.
    for header in ("HTTP_CF_CONNECTING_IP", "HTTP_TRUE_CLIENT_IP"):
        value = request.META.get(header)
        if value:
            return value.strip()
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR", "")


_client_ip = client_ip


def _register_failed_attempt(request):
    key = f"admin-login:{client_ip(request)}"
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, ADMIN_LOGIN_WINDOW)


@receiver(user_login_failed)
def _count_failed_admin_login(sender, credentials=None, request=None, **kwargs):
    """Un vrai échec de mot de passe sur la page de connexion de l'admin."""
    if request is None or request.path != ADMIN_LOGIN_PATH:
        return
    _register_failed_attempt(request)


class SecurityHeadersMiddleware:
    """En-têtes de sécurité absents des réglages natifs de Django."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        return response


class AdminLoginRateLimitMiddleware:
    """Limite les échecs de connexion à l'admin par IP (5 par heure)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        is_login_post = request.method == "POST" and request.path == ADMIN_LOGIN_PATH
        key = f"admin-login:{client_ip(request)}" if is_login_post else None

        if is_login_post and cache.get(key, 0) >= ADMIN_LOGIN_LIMIT:
            response = HttpResponse("Trop de tentatives de connexion. Réessayez plus tard.", status=429)
            response["Retry-After"] = str(ADMIN_LOGIN_WINDOW)
            return response

        response = self.get_response(request)

        if is_login_post and 300 <= response.status_code < 400:
            # Succès : on repart de zéro pour l'utilisateur légitime.
            cache.delete(key)

        return response


class PasswordResetRateLimitMiddleware:
    """Limite les demandes de réinitialisation de mot de passe par IP (5 par heure)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        is_reset_request = (
            request.method == "POST" and request.path == ADMIN_RESET_PATH
        ) or (
            request.method == "GET" and request.path == ADMIN_RESET_DIRECT_PATH
        )
        key = f"admin-reset:{client_ip(request)}" if is_reset_request else None

        if is_reset_request and cache.get(key, 0) >= ADMIN_RESET_LIMIT:
            response = HttpResponse(
                "Trop de demandes de réinitialisation. Réessayez plus tard.",
                status=429,
            )
            response["Retry-After"] = str(ADMIN_RESET_WINDOW)
            return response

        response = self.get_response(request)

        if is_reset_request:
            # Toute demande compte, quel que soit le statut (anti-spam/anti-DoS).
            try:
                cache.incr(key)
            except ValueError:
                cache.set(key, 1, ADMIN_RESET_WINDOW)

        return response
