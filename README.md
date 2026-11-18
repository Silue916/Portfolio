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

### Déployer sur Render

Le service Web et sa base PostgreSQL doivent utiliser la même région. Dans les paramètres du service Render, indiquez :

- **Build Command** : `./build.sh`
- **Start Command** : `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
- **`DATABASE_URL`** : l’URL interne de la base PostgreSQL Render, disponible dans le menu **Connect** de la base.
- **`DJANGO_SECRET_KEY`** : une valeur générée dans Render, jamais une clé enregistrée dans le dépôt.
- **`DJANGO_DEBUG`** : `0`

Le script `build.sh` installe les dépendances, collecte les fichiers statiques et applique les migrations. Render fournit automatiquement le nom d’hôte du service ; le projet l’ajoute aux hôtes et origines CSRF autorisés.

Les fichiers téléversés dans `media/` restent exclus de Git. Il faut les téléverser à nouveau dans l’administration Render ou configurer un stockage persistant pour conserver la photo de profil entre les déploiements.

Pour un autre hébergeur, définissez `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` et `DATABASE_URL` dans sa configuration d’environnement. Configurez aussi HTTPS et, si nécessaire, `DJANGO_CSRF_TRUSTED_ORIGINS`.


## Sécurité

- **En-têtes de sécurité** : Content-Security-Policy stricte et Permissions-Policy sur toutes les pages (voir `portfolio/middleware.py`), HSTS d'un an, cookies sécurisés, clic interdit (`X-Frame-Options: DENY`) — voir `config/settings.py`.
- **`/api/contact/`** : 5 messages par heure et par IP, piège à robots, et refus des requêtes cross-origin venant d'un navigateur (en-tête `Origin` externe). Les clients scripts (curl, intégrations) sans `Origin` restent acceptés.
- **`/admin/login/`** : après 5 échecs de mot de passe depuis la même IP en une heure, les nouvelles tentatives reçoivent une erreur 429 ; une connexion réussie remet le compteur à zéro. Seuls les vrais refus d'identifiant/mot de passe sont comptés — la page « entrez votre code » du flux 2FA n'épuise pas la limite, et les codes erronés sont de toute façon freinés par le délai exponentiel de django-otp sur chaque appareil.
- **Double authentification (2FA)** : l'administration exige un second facteur en plus du mot de passe — jeton TOTP (Google Authenticator, Authy…) ou jeton statique de secours (générés dans l'admin, section « Static Tokens »). Sans second facteur, aucune page d'administration n'est accessible.
- **Récupération de compte par email** : le lien « Mot de passe oublié ? » de la page de connexion envoie **directement** un email à l'adresse du compte administrateur, sans formulaire ni saisie. L'email contient un lien sécurisé à usage unique, valable 1 heure. L'envoi passe par l'**API HTTPS de Resend** (`django-anymail`) car Render (plan gratuit) bloque les ports SMTP ; la clé `RESEND_API_KEY` et l'expéditeur `DEFAULT_FROM_EMAIL` vivent uniquement en variables d'environnement. Limité à 5 demandes par heure et par IP, en partage avec le formulaire de secours `/admin/password_reset/`. En cas de téléphone 2FA perdu, l'accès se rétablit côté serveur : création d'un nouvel appareil TOTP via `manage.py shell` — aucune porte dérobée par email.


## Vérifications

```bash
python manage.py check
python manage.py test
```
# Portfolio
