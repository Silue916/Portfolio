import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.core.cache import cache
from django.http import HttpResponseNotAllowed
from django.shortcuts import redirect, render

from .forms import ContactForm
from .middleware import client_ip
from .models import Certificate, Profile, Project, Skill
from .notifications import notify_contact_message

logger = logging.getLogger(__name__)

# Même limite que /api/contact/ (compteur partagé) : le formulaire de la
# page d'accueil ne doit pas être un moyen de contourner l'anti-spam.
CONTACT_RATE_LIMIT = 5
CONTACT_RATE_WINDOW = 3600  # secondes


def _contact_rate_limited(request):
    key = f"api-contact:{client_ip(request)}"
    try:
        count = cache.incr(key)
    except ValueError:
        count = 1
        cache.set(key, count, CONTACT_RATE_WINDOW)
    return count > CONTACT_RATE_LIMIT


def direct_password_reset(request):
    """Envoie le lien de réinitialisation à l'administrateur, sans formulaire."""
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    email = (
        get_user_model()
        .objects.filter(is_superuser=True, is_active=True)
        .exclude(email="")
        .order_by("pk")
        .values_list("email", flat=True)
        .first()
    )

    if email:
        form = PasswordResetForm({"email": email})
        if form.is_valid():
            form.save(
                request=request,
                use_https=request.is_secure(),
                from_email=settings.DEFAULT_FROM_EMAIL,
            )
        else:
            logger.warning("Adresse email administrateur invalide : %r", email)
    else:
        logger.warning("Aucun superutilisateur actif avec adresse email.")

    return redirect("password_reset_done")


def home(request):
    profile = Profile.objects.first() or Profile()
    form = ContactForm()

    if request.method == "POST":
        # Piège à robots : réponse identique à un succès, sans enregistrement.
        if str(request.POST.get("website", "") or "").strip():
            messages.success(request, "Merci pour votre message. Je vous répondrai bientôt.")
            return redirect("home")
        if _contact_rate_limited(request):
            messages.error(
                request, "Trop de messages envoyés. Réessayez plus tard."
            )
            return redirect("home")
        form = ContactForm(request.POST)
        if form.is_valid():
            contact_message = form.save()
            notify_contact_message(contact_message)
            messages.success(request, "Merci pour votre message. Je vous répondrai bientôt.")
            return redirect("home")

    context = {
        "profile": profile,
        "projects": Project.objects.all(),
        "skills": Skill.objects.all(),
        "certificates": Certificate.objects.all(),
        "form": form,
    }
    return render(request, "portfolio/home.html", context)
