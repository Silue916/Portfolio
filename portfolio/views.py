import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.http import HttpResponseNotAllowed
from django.shortcuts import redirect, render

from .forms import ContactForm
from .models import Profile, Project, Skill

logger = logging.getLogger(__name__)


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
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Merci pour votre message. Je vous répondrai bientôt.")
            return redirect("home")

    context = {
        "profile": profile,
        "projects": Project.objects.all(),
        "skills": Skill.objects.all(),
        "form": form,
    }
    return render(request, "portfolio/home.html", context)
