"""Mise à jour du contenu public (décembre 2026).

Ajoute le projet KOVIA, actualise college et le Portfolio, et renseigne
les 15 certificats. Décision du propriétaire (2026-12-18) : seuls les
projets déployés restent affichés (KOVIA, college, Portfolio) ;
TAXE-CONNECT-CI et EMSP, non déployés, sont retirés. Le modèle Project
n'a pas de champ publié/visible : retrait par suppression dans cette
migration (irréversible au retour arrière, les deux fiches pourront être
recréées dans l'admin si un jour ils sont déployés).
Aucun lien vers un dépôt privé.
"""

from django.db import migrations

CERTIFICATES = [
    ("Networking Basics", "reseaux"),
    ("Network Addressing and Basic Troubleshooting", "reseaux"),
    ("Introduction to IoT and Digital Transformation", "reseaux"),
    ("Introduction to Cybersecurity", "cybersecurite"),
    ("Cybersecurity Defense Analyst Career Path", "cybersecurite"),
    ("Introduction to Data Science", "data-ia"),
    ("Introduction to Modern AI", "data-ia"),
    ("L'IA pour les professionnels", "data-ia"),
    ("Sciences et analyses des données", "data-ia"),
    ("Using Computer and Mobile Devices", "numerique"),
    ("Digital Awareness", "numerique"),
    ("Compétences en affaires numériques", "numerique"),
    ("Discovering Entrepreneurship", "numerique"),
    ("Gestion de projet Agile", "numerique"),
    ("L'informatique au service de mon entreprise", "numerique"),
]


def update_content(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    Certificate = apps.get_model("portfolio", "Certificate")

    if not Project.objects.exists():
        # Base neuve (tests, première installation) : rien à mettre à jour.
        for index, (title, category) in enumerate(CERTIFICATES, start=1):
            Certificate.objects.update_or_create(
                title=title, defaults={"category": category, "order": index}
            )
        return

    Project.objects.update_or_create(
        title="KOVIA — recette journalière et pièces du véhicule",
        defaults={
            "summary": "Application mobile pour les petits propriétaires de véhicules "
            "en recette journalière en Côte d'Ivoire : « Tes papiers sont calés. »",
            "description": "Versements des chauffeurs même hors-ligne, arriérés "
            "automatiques, reçus QR vérifiables, alertes sur les papiers du véhicule "
            "et écran chauffeur « Mes pièces » (carte grise, assurance, visite "
            "technique, vignette) avec QR signé par pièce. Déclaration de panne "
            "vocale pour les utilisateurs peu lettrés. API déployée en production ; "
            "candidature envoyée à l'Allianz MoveNow Social Innovation Challenge "
            "(décembre 2026).",
            "technologies": "Flutter, PHP, PostgreSQL, Render, Neon",
            "project_url": "",
            "source_url": "",
            "featured": True,
            "order": 1,
        },
    )

    college = Project.objects.filter(title__icontains="gestion scolaire").first()
    college_fields = {
        "title": "Application de gestion scolaire (college)",
        "summary": "Plateforme complète de gestion d'un collège, en production : "
        "de la préinscription au bulletin, pour 8 profils d'utilisateurs.",
        "description": "Espaces dédiés super admin, direction, scolarité, "
        "comptabilité, enseignants, élèves et parents. Préinscriptions, notes et "
        "bulletins PDF, absences, emploi du temps, fin d'année, messagerie "
        "école-familles au modèle WhatsApp, paiements Mobile Money et notifications "
        "SMS prêts à brancher. 216 tests automatisés, déployée sur Render + Neon.",
        "technologies": "PHP, PostgreSQL, Docker, Render, Neon",
        "project_url": "https://college-ups1.onrender.com",
        "source_url": "",
        "featured": False,
        "order": 2,
    }
    if college:
        for field, value in college_fields.items():
            setattr(college, field, value)
        college.save()
    else:
        Project.objects.create(**college_fields)

    # Projets non déployés : retirés de l'affichage public (décision du
    # propriétaire). Pas de champ publié/visible sur Project, donc
    # suppression des fiches TAXE-CONNECT-CI et EMSP.
    Project.objects.filter(title__icontains="taxe").delete()
    Project.objects.filter(title__icontains="emsp").delete()

    portfolio = Project.objects.filter(title__icontains="portfolio").first()
    if portfolio:
        portfolio.summary = (
            "Ce site : portfolio personnel Django, administrable, déployé en continu."
        )
        portfolio.description = (
            "Page publique au design soigné, contenu géré depuis l'admin Django, "
            "formulaire de contact protégé anti-spam, médias sur Cloudinary, "
            "intégration continue GitHub et déploiement Render."
        )
        portfolio.technologies = "Python, Django, PostgreSQL, Cloudinary, Render"
        portfolio.project_url = "https://portfolio-nl18.onrender.com"
        portfolio.source_url = ""
        portfolio.order = 3
        portfolio.save()

    for index, (title, category) in enumerate(CERTIFICATES, start=1):
        Certificate.objects.update_or_create(
            title=title, defaults={"category": category, "order": index}
        )


def remove_certificates(apps, schema_editor):
    Certificate = apps.get_model("portfolio", "Certificate")
    Certificate.objects.filter(title__in=[title for title, _ in CERTIFICATES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0004_certificate"),
    ]

    operations = [
        migrations.RunPython(update_content, remove_certificates),
    ]
