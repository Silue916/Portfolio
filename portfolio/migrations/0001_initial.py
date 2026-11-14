import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="ContactMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, verbose_name="nom")),
                ("email", models.EmailField(max_length=254, verbose_name="adresse e-mail")),
                ("subject", models.CharField(max_length=160, verbose_name="sujet")),
                ("message", models.TextField(max_length=5000, verbose_name="message")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="reçu le")),
            ],
            options={
                "verbose_name": "message reçu",
                "verbose_name_plural": "messages reçus",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="Profile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(default="Alex Martin", max_length=100, verbose_name="nom")),
                ("role", models.CharField(default="Développeur·se web", max_length=160, verbose_name="titre professionnel")),
                ("tagline", models.CharField(default="Je conçois des expériences numériques utiles, élégantes et accessibles.", max_length=240, verbose_name="accroche")),
                ("about", models.TextField(default="Passionné·e par le web et les idées bien construites, je transforme les besoins en produits numériques simples et soignés.", verbose_name="à propos")),
                ("email", models.EmailField(blank=True, max_length=254, verbose_name="adresse e-mail")),
                ("location", models.CharField(blank=True, max_length=120, verbose_name="localisation")),
                ("github_url", models.URLField(blank=True, max_length=200, verbose_name="profil GitHub")),
                ("linkedin_url", models.URLField(blank=True, max_length=200, verbose_name="profil LinkedIn")),
                ("resume_url", models.URLField(blank=True, max_length=200, verbose_name="lien vers le CV")),
                ("theme", models.CharField(choices=[("ocean", "Océan"), ("violet", "Violet"), ("sunset", "Coucher de soleil")], default="ocean", max_length=16, verbose_name="thème visuel")),
            ],
            options={
                "verbose_name": "profil",
                "verbose_name_plural": "profil",
            },
        ),
        migrations.CreateModel(
            name="Project",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=120, verbose_name="titre")),
                ("summary", models.CharField(max_length=240, verbose_name="résumé")),
                ("description", models.TextField(blank=True, verbose_name="description")),
                ("technologies", models.CharField(blank=True, help_text="Séparez les technologies par des virgules.", max_length=240, verbose_name="technologies")),
                ("project_url", models.URLField(blank=True, max_length=200, verbose_name="lien du projet")),
                ("source_url", models.URLField(blank=True, max_length=200, verbose_name="lien du code source")),
                ("featured", models.BooleanField(default=False, verbose_name="mettre en avant")),
                ("order", models.PositiveIntegerField(default=0, verbose_name="ordre d'affichage")),
            ],
            options={
                "verbose_name": "projet",
                "verbose_name_plural": "projets",
                "ordering": ["order", "title"],
            },
        ),
        migrations.CreateModel(
            name="Skill",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80, verbose_name="compétence")),
                ("category", models.CharField(choices=[("frontend", "Front-end"), ("backend", "Back-end"), ("tools", "Outils"), ("other", "Autres")], default="other", max_length=16, verbose_name="catégorie")),
                ("proficiency", models.PositiveSmallIntegerField(default=75, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name="maîtrise (%)")),
                ("order", models.PositiveIntegerField(default=0, verbose_name="ordre d'affichage")),
            ],
            options={
                "verbose_name": "compétence",
                "verbose_name_plural": "compétences",
                "ordering": ["category", "order", "name"],
            },
        ),
    ]
