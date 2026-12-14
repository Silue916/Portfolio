#!/usr/bin/env bash
set -o errexit

python -m pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Crée le superutilisateur uniquement si ses variables sont définies
# (DJANGO_SUPERUSER_USERNAME, DJANGO_SUPERUSER_EMAIL, DJANGO_SUPERUSER_PASSWORD).
# Sans elles, l'étape est sautée au lieu d'échouer en silence à chaque build.
# Si le compte existe déjà, createsuperuser échoue sans bloquer le déploiement.
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_EMAIL" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  python manage.py createsuperuser --noinput || true
else
  echo "Variables DJANGO_SUPERUSER_* absentes : création du superutilisateur sautée."
fi
