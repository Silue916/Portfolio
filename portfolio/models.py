from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models

from .storages import certificate_storage


class Profile(models.Model):
    THEME_CHOICES = [
        ("ocean", "Océan"),
        ("violet", "Violet"),
        ("sunset", "Coucher de soleil"),
    ]

    name = models.CharField("nom", max_length=100, default="Alex Martin")
    role = models.CharField("titre professionnel", max_length=160, default="Développeur·se web")
    tagline = models.CharField(
        "accroche",
        max_length=240,
        default="Je conçois des expériences numériques utiles, élégantes et accessibles.",
    )
    about = models.TextField(
        "à propos",
        default="Passionné·e par le web et les idées bien construites, je transforme "
        "les besoins en produits numériques simples et soignés.",
    )
    personality = models.TextField("ma personnalité", blank=True)
    skills_intro = models.CharField(
        "introduction des compétences",
        max_length=240,
        default="Les outils que j’utilise pour donner vie aux idées.",
    )
    photo = models.ImageField("photo de profil", upload_to="profile/", blank=True)
    email = models.EmailField("adresse e-mail", blank=True)
    location = models.CharField("localisation", max_length=120, blank=True)
    github_url = models.URLField("profil GitHub", blank=True)
    linkedin_url = models.URLField("profil LinkedIn", blank=True)
    resume_url = models.URLField("lien vers le CV", blank=True)
    theme = models.CharField("thème visuel", max_length=16, choices=THEME_CHOICES, default="ocean")

    class Meta:
        verbose_name = "profil"
        verbose_name_plural = "profil"

    def __str__(self):
        return self.name


class Project(models.Model):
    title = models.CharField("titre", max_length=120)
    summary = models.CharField("résumé", max_length=240)
    description = models.TextField("description", blank=True)
    technologies = models.CharField(
        "technologies",
        max_length=240,
        blank=True,
        help_text="Séparez les technologies par des virgules.",
    )
    project_url = models.URLField("lien du projet", blank=True)
    source_url = models.URLField("lien du code source", blank=True)
    featured = models.BooleanField("mettre en avant", default=False)
    order = models.PositiveIntegerField("ordre d'affichage", default=0)

    class Meta:
        ordering = ["order", "title"]
        verbose_name = "projet"
        verbose_name_plural = "projets"

    def __str__(self):
        return self.title

    @property
    def technology_list(self):
        return [technology.strip() for technology in self.technologies.split(",") if technology.strip()]


class Skill(models.Model):
    CATEGORY_CHOICES = [
        ("frontend", "Front-end"),
        ("backend", "Back-end"),
        ("tools", "Outils"),
        ("other", "Autres"),
    ]

    name = models.CharField("compétence", max_length=80)
    category = models.CharField("catégorie", max_length=16, choices=CATEGORY_CHOICES, default="other")
    proficiency = models.PositiveSmallIntegerField(
        "maîtrise (%)",
        default=75,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    order = models.PositiveIntegerField("ordre d'affichage", default=0)

    class Meta:
        ordering = ["category", "order", "name"]
        verbose_name = "compétence"
        verbose_name_plural = "compétences"

    def __str__(self):
        return self.name


class Certificate(models.Model):
    CATEGORY_CHOICES = [
        ("reseaux", "Réseaux & IoT"),
        ("cybersecurite", "Cybersécurité"),
        ("data-ia", "Data & IA"),
        ("numerique", "Numérique & business"),
        ("autre", "Autres"),
    ]

    title = models.CharField("titre", max_length=160)
    issuer = models.CharField("organisme", max_length=120, blank=True)
    category = models.CharField(
        "catégorie", max_length=20, choices=CATEGORY_CHOICES, default="autre"
    )
    credential_url = models.URLField("lien de vérification", blank=True)
    pdf = models.FileField(
        "certificat (PDF)",
        upload_to="certificates/",
        storage=certificate_storage,
        blank=True,
        validators=[FileExtensionValidator(["pdf"])],
        help_text="Le PDF s'ouvre au clic sur le certificat, dans un nouvel onglet.",
    )
    order = models.PositiveIntegerField("ordre d'affichage", default=0)

    class Meta:
        ordering = ["order", "title"]
        verbose_name = "certificat"
        verbose_name_plural = "certificats"

    @property
    def pdf_available(self):
        """Vrai si un PDF peut être servi : stockage ou fichier versionné."""
        if self.pdf:
            return True
        from .certificate_import import CERTIFICATE_FILES, DATA_DIR

        filename = CERTIFICATE_FILES.get(self.title)
        return bool(filename and (DATA_DIR / filename).exists())

    def __str__(self):
        return self.title


class ContactMessage(models.Model):
    name = models.CharField("nom", max_length=100)
    email = models.EmailField("adresse e-mail")
    subject = models.CharField("sujet", max_length=160)
    message = models.TextField("message", max_length=5000)
    created_at = models.DateTimeField("reçu le", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "message reçu"
        verbose_name_plural = "messages reçus"

    def __str__(self):
        return f"{self.subject} — {self.name}"
