from django.contrib import admin

from .models import Certificate, ContactMessage, Profile, Project, Skill


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Présentation", {"fields": ["name", "role", "tagline", "photo", "about", "personality"]}),
        ("Compétences", {"fields": ["skills_intro"]}),
        ("Contact et réseaux", {"fields": ["email", "location", "github_url", "linkedin_url", "resume_url"]}),
        ("Apparence", {"fields": ["theme"]}),
    ]

    def has_add_permission(self, request):
        return not Profile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["title", "featured", "order"]
    list_editable = ["featured", "order"]
    search_fields = ["title", "summary", "technologies"]
    ordering = ["order", "title"]


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "proficiency", "order"]
    list_editable = ["category", "proficiency", "order"]
    list_filter = ["category"]
    ordering = ["category", "order", "name"]


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "issuer", "has_pdf", "order"]
    list_editable = ["category", "order"]
    list_filter = ["category"]
    search_fields = ["title", "issuer"]
    ordering = ["order", "title"]

    @admin.display(boolean=True, description="PDF")
    def has_pdf(self, obj):
        return bool(obj.pdf)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ["subject", "name", "email", "created_at"]
    search_fields = ["subject", "name", "email", "message"]
    readonly_fields = ["name", "email", "subject", "message", "created_at"]
    fields = readonly_fields
    ordering = ["-created_at"]

    def has_add_permission(self, request):
        return False
