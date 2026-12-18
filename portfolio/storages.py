"""Stockage des PDF de certificats.

En production (CLOUDINARY_URL définie), les PDF partent sur Cloudinary
en type « raw » : le stockage média par défaut est typé « image », qui
ne convient pas à la livraison de PDF. En local et en tests, disque
local (MEDIA_ROOT), comme la photo de profil.
"""

from django.conf import settings
from django.core.files.storage import FileSystemStorage


def certificate_storage():
    if getattr(settings, "CLOUDINARY_URL", ""):
        from cloudinary_storage.storage import RawMediaCloudinaryStorage

        return RawMediaCloudinaryStorage()
    return FileSystemStorage()
