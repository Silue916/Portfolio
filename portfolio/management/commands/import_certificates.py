"""Réimporte les PDF de certificats versionnés (voir certificate_import).

Utile après un déploiement si l'import automatique de la migration
0007 a échoué (réseau Cloudinary indisponible pendant le build) :
``python manage.py import_certificates`` (ajouter ``--force`` pour
remplacer les PDF déjà attachés).
"""

from django.core.management.base import BaseCommand

from portfolio.certificate_import import import_certificate_pdfs
from portfolio.models import Certificate


class Command(BaseCommand):
    help = "Attache les PDF versionnés aux certificats de même titre."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Remplacer aussi les PDF déjà attachés.",
        )

    def handle(self, *args, **options):
        report = import_certificate_pdfs(
            Certificate, force=options["force"], log=self.stdout.write
        )
        self.stdout.write(
            f"Importés : {len(report['imported'])}, "
            f"sautés (déjà présents) : {len(report['skipped'])}, "
            f"manquants : {len(report['missing'])}."
        )
