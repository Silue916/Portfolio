"""Notification e-mail optionnelle des messages du formulaire de contact.

Activée uniquement si la variable d'environnement
``CONTACT_NOTIFICATION_EMAIL`` est définie (voir ``config/settings.py``).
Le message est toujours enregistré en base avant l'appel à cette fonction :
un échec d'envoi est journalisé et ne fait jamais perdre le message.
"""

import logging

from django.conf import settings
from django.core.mail import EmailMessage

logger = logging.getLogger(__name__)


def notify_contact_message(contact_message):
    """Envoie une notification pour un message déjà enregistré.

    Retourne True si un e-mail a été envoyé, False si la notification est
    désactivée ou si l'envoi a échoué.
    """
    recipient = getattr(settings, "CONTACT_NOTIFICATION_EMAIL", "")
    if not recipient:
        return False

    email = EmailMessage(
        subject=f"[Portfolio] Nouveau message : {contact_message.subject}",
        body=(
            f"Nom : {contact_message.name}\n"
            f"E-mail : {contact_message.email}\n"
            f"Sujet : {contact_message.subject}\n\n"
            f"{contact_message.message}\n"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient],
        reply_to=[contact_message.email],
    )
    try:
        email.send(fail_silently=False)
    except Exception:
        logger.exception(
            "Échec de la notification e-mail pour le message de contact %s",
            contact_message.pk,
        )
        return False
    return True
