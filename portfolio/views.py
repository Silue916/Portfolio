import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.core.cache import cache
from django.http import FileResponse, Http404, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify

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


def certificate_viewer(request, pk):
    """Visionneuse d'un certificat avec retour évident vers le portfolio.

    Sur iPhone, ouvrir le PDF directement (même en nouvel onglet) laisse
    l'utilisateur sans moyen visible de revenir. Cette page garde donc
    un en-tête fixe avec un bouton « Retour au portfolio » bien visible
    au-dessus du PDF affiché en dessous, dans le même onglet.
    """
    certificate = get_object_or_404(Certificate, pk=pk)
    if not certificate.pdf_available:
        raise Http404("Certificat introuvable.")
    from .certificate_import import CERTIFICATE_FILES, DATA_DIR

    versioned = CERTIFICATE_FILES.get(certificate.title)
    preview = (
        DATA_DIR / "previews" / f"{versioned.rsplit('.', 1)[0]}.jpg"
        if versioned else None
    )
    return render(
        request,
        "portfolio/certificate.html",
        {
            "certificate": certificate,
            # Aperçu image : fiable sur iPhone, où un PDF en iframe
            # peut rester blanc ou non défilant.
            "preview_available": bool(preview and preview.exists()),
        },
    )


def certificate_preview(request, pk):
    """Sert l'aperçu image (première page) d'un certificat versionné."""
    certificate = get_object_or_404(Certificate, pk=pk)
    from .certificate_import import CERTIFICATE_FILES, DATA_DIR

    versioned = CERTIFICATE_FILES.get(certificate.title)
    if versioned:
        path = DATA_DIR / "previews" / f"{versioned.rsplit('.', 1)[0]}.jpg"
        if path.exists():
            return FileResponse(
                path.open("rb"), content_type="image/jpeg",
                filename=path.name, as_attachment=False,
            )
    raise Http404("Aperçu introuvable.")


def certificate_pdf(request, pk):
    """Sert le PDF d'un certificat depuis le portfolio lui-même.

    La livraison Cloudinary des PDF est restreinte sur le compte (401),
    donc l'affichage ne dépend plus de l'URL du stockage : on lit le
    fichier via le stockage, avec repli sur le PDF versionné dans le
    dépôt (``certificates_data/``). Aucun chemin interne n'est exposé.
    """
    certificate = get_object_or_404(Certificate, pk=pk)
    filename = f"{slugify(certificate.title) or 'certificat'}.pdf"

    if certificate.pdf:
        try:
            handle = certificate.pdf.open("rb")
            # Force une première lecture : un stockage distant restreint
            # (Cloudinary 401) échoue ici et bascule sur le repli.
            first = handle.read(1)
            if not first:
                raise OSError("PDF vide dans le stockage")
            handle.seek(0)
            return FileResponse(
                handle, content_type="application/pdf",
                filename=filename, as_attachment=False,
            )
        except Exception:
            logger.warning(
                "Lecture du PDF du certificat %s impossible via le "
                "stockage, repli sur le fichier versionné.", certificate.pk,
            )

    from .certificate_import import CERTIFICATE_FILES, DATA_DIR

    versioned = CERTIFICATE_FILES.get(certificate.title)
    if versioned:
        path = DATA_DIR / versioned
        if path.exists():
            return FileResponse(
                path.open("rb"), content_type="application/pdf",
                filename=filename, as_attachment=False,
            )

    raise Http404("Certificat introuvable.")
