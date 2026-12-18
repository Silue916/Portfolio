"""Attache les 15 PDF de certificats versionnés dans le dépôt.

Au déploiement, ``build.sh`` lance ``migrate`` : chaque PDF part vers
le stockage configuré (Cloudinary « raw » en production) et devient
cliquable sur la page publique. Si le téléversement échoue pendant le
build (réseau), le déploiement continue et la commande
``python manage.py import_certificates`` permet de réessayer.
"""

from django.db import migrations


def import_pdfs(apps, schema_editor):
    from portfolio.certificate_import import import_certificate_pdfs

    Certificate = apps.get_model("portfolio", "Certificate")
    try:
        import_certificate_pdfs(Certificate)
    except Exception as error:  # ne jamais bloquer un déploiement
        print(
            "Import des PDF de certificats reporté "
            f"({error!r}) : relancer `python manage.py import_certificates`."
        )


def detach_pdfs(apps, schema_editor):
    Certificate = apps.get_model("portfolio", "Certificate")
    for certificate in Certificate.objects.exclude(pdf=""):
        certificate.pdf.delete(save=False)
        certificate.pdf = ""
        certificate.save(update_fields=["pdf"])


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0006_certificate_pdf"),
    ]

    operations = [
        migrations.RunPython(import_pdfs, detach_pdfs),
    ]
