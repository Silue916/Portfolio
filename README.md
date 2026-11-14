# Portfolio Django personnalisable

Un portfolio responsive en français, administrable avec Django. Le profil, les projets, les compétences et les messages reçus sont gérés depuis `/admin/`.
Le projet s’appuie sur la documentation Django fournie à la racine.

## Installation

Créez une base PostgreSQL nommée `portfolio` (ou choisissez-en une autre avec `POSTGRES_DB`) et configurez les variables `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` et `POSTGRES_PORT` si les valeurs locales par défaut ne conviennent pas.

Exemple pour PostgreSQL local :

```bash
createdb -h 127.0.0.1 -U postgres portfolio
```

Pour une base avec mot de passe, configurez-le dans votre environnement plutôt que de l’écrire dans le code :

```bash
export POSTGRES_PASSWORD='votre-mot-de-passe'
```

Les autres variables de connexion utilisent les valeurs `POSTGRES_DB=portfolio`, `POSTGRES_USER=postgres`, `POSTGRES_HOST=127.0.0.1` et `POSTGRES_PORT=5432` par défaut.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Ouvrez `http://127.0.0.1:8000/` pour le portfolio et `http://127.0.0.1:8000/admin/` pour le personnaliser. Dans l’administration, créez un profil (une seule fiche), téléversez votre photo, décrivez votre personnalité, personnalisez l’introduction des compétences, ajoutez vos projets et compétences, puis consultez les messages reçus.

Le formulaire de contact enregistre les messages dans la base de données ; il ne transmet pas de courriel. Le thème (océan, violet ou coucher de soleil), la photo, les liens, le texte du profil et l’ordre des contenus sont modifiables depuis l’administration. En production, configurez l’hébergement et la sauvegarde des fichiers téléversés du dossier `media/`.

## Configuration de déploiement

Définissez `DJANGO_SECRET_KEY` avec une clé secrète propre à l’environnement, `DJANGO_DEBUG=0` et `DJANGO_ALLOWED_HOSTS` avec les noms d’hôtes autorisés avant de déployer. Configurez également HTTPS et la collecte des fichiers statiques pour votre hébergeur.


## Vérifications

```bash
python manage.py check
python manage.py test
```
# Portfolio
