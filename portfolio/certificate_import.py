"""Import des PDF de certificats versionnés dans le dépôt.

Les 15 PDF (3,3 Mo au total) vivent dans ``certificates_data/`` à côté
de ce module. L'import les attache aux certificats de même titre via
le stockage configuré (Cloudinary « raw » en production, disque local
sinon), de sorte que le portfolio les serve lui-même, sans lien Drive
public. Idempotent : un certificat qui a déjà son PDF est sauté, sauf
``force=True``.
"""

from pathlib import Path

from django.core.files import File

DATA_DIR = Path(__file__).resolve().parent / "certificates_data"

# Titre du certificat (tel qu'en base) -> fichier PDF versionné.
CERTIFICATE_FILES = {
    "Networking Basics": "networking-basics.pdf",
    "Network Addressing and Basic Troubleshooting": (
        "network-addressing-and-basic-troubleshooting.pdf"
    ),
    "Introduction to IoT and Digital Transformation": (
        "introduction-to-iot-and-digital-transformation.pdf"
    ),
    "Introduction to Cybersecurity": "introduction-to-cybersecurity.pdf",
    "Cybersecurity Defense Analyst Career Path": (
        "cybersecurity-defense-analyst-career-path.pdf"
    ),
    "Introduction to Data Science": "introduction-to-data-science.pdf",
    "Introduction to Modern AI": "introduction-to-modern-ai.pdf",
    "L'IA pour les professionnels": "lia-pour-les-professionnels.pdf",
    "Sciences et analyses des données": "sciences-et-analyses-des-donnees.pdf",
    "Using Computer and Mobile Devices": "using-computer-and-mobile-devices.pdf",
    "Digital Awareness": "digital-awareness.pdf",
    "Compétences en affaires numériques": "competences-en-affaires-numeriques.pdf",
    "Discovering Entrepreneurship": "discovering-entrepreneurship.pdf",
    "Gestion de projet Agile": "gestion-de-projet-agile.pdf",
    "L'informatique au service de mon entreprise": (
        "linformatique-au-service-de-mon-entreprise.pdf"
    ),
}


def import_certificate_pdfs(Certificate, force=False, log=print):
    """Attache chaque PDF versionné à son certificat. Retourne un bilan."""
    imported, skipped, missing = [], [], []
    for title, filename in CERTIFICATE_FILES.items():
        certificate = Certificate.objects.filter(title=title).first()
        path = DATA_DIR / filename
        if certificate is None or not path.exists():
            missing.append(title)
            log(f"Certificat introuvable ou PDF absent : {title}")
            continue
        if certificate.pdf and not force:
            skipped.append(title)
            continue
        with path.open("rb") as handle:
            certificate.pdf.save(filename, File(handle), save=True)
        imported.append(title)
        log(f"PDF importé : {title}")
    return {"imported": imported, "skipped": skipped, "missing": missing}
