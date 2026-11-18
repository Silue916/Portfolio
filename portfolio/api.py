import json

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .forms import ContactForm
from .models import Profile, Project, Skill

CONTACT_RATE_LIMIT = 5
CONTACT_RATE_WINDOW = 3600  # secondes


def _same_origin(request, origin):
    """Accepte l'origine du site (http/https) ou l'absence d'origine (curl, scripts)."""
    host = request.get_host()
    return origin in (f"https://{host}", f"http://{host}")


def _client_ip(request):
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def _count_and_check_rate_limit(request):
    """Incrémente le compteur par IP et dit si la limite est dépassée."""
    key = f"api-contact:{_client_ip(request)}"
    try:
        count = cache.incr(key)
    except ValueError:
        count = 1
        cache.set(key, count, CONTACT_RATE_WINDOW)
    return count > CONTACT_RATE_LIMIT


@require_GET
def profile(request):
    profile = Profile.objects.first()
    data = {
        "name": profile.name if profile else "",
        "role": profile.role if profile else "",
        "tagline": profile.tagline if profile else "",
        "about": profile.about if profile else "",
        "personality": profile.personality if profile else "",
        "skills_intro": profile.skills_intro if profile else "",
        "photo": request.build_absolute_uri(profile.photo.url) if profile and profile.photo else None,
        "email": profile.email if profile else "",
        "location": profile.location if profile else "",
        "github_url": profile.github_url if profile else "",
        "linkedin_url": profile.linkedin_url if profile else "",
        "resume_url": profile.resume_url if profile else "",
        "theme": profile.theme if profile else "ocean",
    }
    return JsonResponse(data)


@require_GET
def projects(request):
    data = [
        {
            "title": project.title,
            "summary": project.summary,
            "description": project.description,
            "technologies": project.technology_list,
            "project_url": project.project_url or None,
            "source_url": project.source_url or None,
            "featured": project.featured,
        }
        for project in Project.objects.all()
    ]
    return JsonResponse(data, safe=False)


@require_GET
def skills(request):
    data = [
        {
            "name": skill.name,
            "category": skill.category,
            "category_label": skill.get_category_display(),
            "proficiency": skill.proficiency,
        }
        for skill in Skill.objects.all()
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt
@require_POST
def contact(request):
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"detail": "Corps JSON invalide."}, status=400)

    # Robots : réponse identique à un succès, sans enregistrement ni comptage.
    if str(payload.pop("website", "") or "").strip():
        return JsonResponse({"ok": True}, status=201)

    # Navigateurs uniquement : refuse les requêtes cross-site (anti-spam CSRF).
    origin = request.headers.get("Origin", "")
    if origin and not _same_origin(request, origin):
        return JsonResponse({"detail": "Origine non autorisée."}, status=403)

    if _count_and_check_rate_limit(request):
        return JsonResponse(
            {"ok": False, "detail": "Trop de messages envoyés. Réessayez plus tard."},
            status=429,
        )

    form = ContactForm(payload)
    if form.is_valid():
        form.save()
        return JsonResponse({"ok": True}, status=201)
    return JsonResponse({"ok": False, "errors": form.errors.get_json_data()}, status=400)
