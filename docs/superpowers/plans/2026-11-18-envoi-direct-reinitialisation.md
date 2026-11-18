# Envoi direct du lien de réinitialisation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un clic sur « Mot de passe oublié ? » envoie immédiatement l'email de réinitialisation à l'administrateur, sans formulaire ni saisie d'adresse.

**Architecture:** Une vue GET dédiée retrouve l'adresse du premier superutilisateur actif et réutilise `PasswordResetForm` (donc Resend et l'expiration à 1 h), puis redirige vers la page « email envoyé ». Le middleware anti-spam compte ces clics dans le même quota que le formulaire existant.

**Tech Stack:** Django 6.1, django-anymail/Resend, tests Django (`manage.py test`), SQLite pour la suite locale.

**Spec:** `docs/superpowers/specs/2026-11-18-envoi-direct-reinitialisation-design.md`

## Global Constraints

- Django 6.1 ; aucune nouvelle dépendance.
- Envoi uniquement via la configuration Resend existante ; aucun secret dans le dépôt.
- Limite de 5 demandes de réinitialisation par heure et par IP, partagée entre le lien direct et le formulaire.
- Lien de réinitialisation valable 1 heure (`PASSWORD_RESET_TIMEOUT = 3600`).
- Textes d'interface en français.
- Le formulaire `/admin/password_reset/` doit rester accessible.

## Review Focus

- Compte admin sans adresse email → redirection vers « envoyé », aucun email (test Task 1).
- Adresse email stockée invalide → redirection vers « envoyé », aucun email (test Task 1).
- Robot ou préchargeur de lien cliquant en boucle → plafond 5/h/IP (test Task 2).
- Formulaire POST et lien direct partagent le même quota (test Task 2).
- Page du formulaire toujours consultable après épuisement du quota direct (test Task 2).

---

### Task 1: Vue d'envoi direct et lien de connexion

**Files:**
- Modify: `portfolio/views.py`
- Modify: `config/urls.py`
- Test: `portfolio/tests.py`

**Interfaces:**
- Consumes: `PasswordResetForm`, `settings.DEFAULT_FROM_EMAIL`, URL name `password_reset_done`.
- Produces: vue `direct_password_reset(request)`, URL `/admin/password_reset/direct/` nommée `admin_password_reset`.

- [ ] **Step 1: Écrire les tests qui échouent**

Dans `portfolio/tests.py`, ajouter `from django.core import mail` en tête (après `from django.core.cache import cache`), puis ajouter cette classe avant `AccountRecoverySettingsTests` :

```python
class DirectPasswordResetTests(TestCase):
    """Le lien de connexion envoie l'email sans demander d'adresse."""

    def setUp(self):
        cache.clear()
        self.admin = get_user_model().objects.create_superuser(
            "Silue916", "admin@example.com", "MotDePasse!42"
        )

    def test_direct_link_sends_email_without_asking_for_address(self):
        response = self.client.get("/admin/password_reset/direct/")

        self.assertRedirects(response, "/admin/password_reset/done/")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["admin@example.com"])

    def test_login_page_links_to_the_direct_url(self):
        response = self.client.get("/admin/login/")

        self.assertContains(response, 'href="/admin/password_reset/direct/"')

    def test_without_admin_email_nothing_is_sent(self):
        self.admin.email = ""
        self.admin.save()

        response = self.client.get("/admin/password_reset/direct/")

        self.assertRedirects(response, "/admin/password_reset/done/")
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_admin_email_sends_nothing(self):
        self.admin.email = "pas-un-email"
        self.admin.save()

        response = self.client.get("/admin/password_reset/direct/")

        self.assertRedirects(response, "/admin/password_reset/done/")
        self.assertEqual(len(mail.outbox), 0)
```

- [ ] **Step 2: Lancer les tests pour vérifier qu'ils échouent**

Run : `cd ~/Documents/projet/porfolio && DATABASE_URL="sqlite:///tmp_test_portfolio.sqlite3" python3 manage.py test portfolio.tests.DirectPasswordResetTests -v 2`

Attendu : 4 échecs (404 sur l'URL directe, lien de connexion encore `/admin/password_reset/`).

- [ ] **Step 3: Implémenter la vue**

Dans `portfolio/views.py`, ajouter les imports :

```python
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.http import HttpResponseNotAllowed
```

puis, après les imports et avant `home` :

```python
logger = logging.getLogger(__name__)


def direct_password_reset(request):
    """Envoie le lien de réinitialisation à l'administrateur, sans formulaire."""
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    email = (
        get_user_model()
        .objects.filter(is_superuser=True, is_active=True)
        .exclude(email="")
        .order_by("pk")
        .values_list("email", flat=True)
        .first()
    )

    if email:
        form = PasswordResetForm({"email": email})
        if form.is_valid():
            form.save(
                request=request,
                use_https=request.is_secure(),
                from_email=settings.DEFAULT_FROM_EMAIL,
            )
        else:
            logger.warning("Adresse email administrateur invalide : %r", email)
    else:
        logger.warning("Aucun superutilisateur actif avec adresse email.")

    return redirect("password_reset_done")
```

- [ ] **Step 4: Brancher l'URL**

Dans `config/urls.py`, ajouter `from portfolio import views as portfolio_views` après les imports Django, puis remplacer le premier bloc `urlpatterns` par :

```python
urlpatterns = [
    # Récupération de compte par email. Depuis Django 6, l'admin n'expose plus
    # ces vues : on les branche nous-mêmes, avant l'include de l'admin.
    # Le lien du formulaire de connexion envoie l'email sans passer par le
    # formulaire ; ce dernier reste accessible en secours sous `password_reset`.
    path(
        "admin/password_reset/direct/",
        portfolio_views.direct_password_reset,
        name="admin_password_reset",
    ),
    path(
        "admin/password_reset/",
        auth_views.PasswordResetView.as_view(),
        name="password_reset",
    ),
    path(
        "admin/password_reset/done/",
        auth_views.PasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "admin/reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "admin/reset/done/",
        auth_views.PasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
    path("admin/", admin.site.urls),
    path("", include("portfolio.urls")),
]
```

- [ ] **Step 5: Lancer les tests de la tâche**

Run : `cd ~/Documents/projet/porfolio && DATABASE_URL="sqlite:///tmp_test_portfolio.sqlite3" python3 manage.py test portfolio.tests.DirectPasswordResetTests -v 2`

Attendu : 4 tests OK.

- [ ] **Step 6: Lancer toute la suite**

Run : `cd ~/Documents/projet/porfolio && DATABASE_URL="sqlite:///tmp_test_portfolio.sqlite3" python3 manage.py test`

Attendu : `OK`, 43 tests.

- [ ] **Step 7: Commit**

```bash
cd ~/Documents/projet/porfolio
rm -f tmp_test_portfolio.sqlite3
git add portfolio/views.py config/urls.py portfolio/tests.py
git commit -m "feat: le lien mot de passe oublie envoie directement l'email"
```

---

### Task 2: Limite anti-spam partagée pour le lien direct

**Files:**
- Modify: `portfolio/middleware.py`
- Test: `portfolio/tests.py`

**Interfaces:**
- Consumes: `direct_password_reset` de la Task 1.
- Produces: constante `ADMIN_RESET_DIRECT_PATH`, compteur `admin-reset:<ip>` partagé.

- [ ] **Step 1: Écrire les tests qui échouent**

Ajouter dans `portfolio/tests.py`, juste après `DirectPasswordResetTests` :

```python
class DirectPasswordResetRateLimitTests(TestCase):
    """Les clics sur le lien direct comptent dans la limite anti-spam."""

    def setUp(self):
        cache.clear()
        get_user_model().objects.create_superuser(
            "Silue916", "admin@example.com", "MotDePasse!42"
        )

    def test_sixth_direct_click_is_rate_limited(self):
        for _ in range(5):
            self.assertEqual(
                self.client.get("/admin/password_reset/direct/").status_code, 302
            )

        self.assertEqual(
            self.client.get("/admin/password_reset/direct/").status_code, 429
        )
        self.assertEqual(len(mail.outbox), 5)

    def test_direct_and_form_share_the_limit(self):
        for _ in range(5):
            self.client.get("/admin/password_reset/direct/")

        response = self.client.post(
            "/admin/password_reset/", {"email": "admin@example.com"}
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(len(mail.outbox), 5)

    def test_form_page_still_available_after_direct_limit(self):
        for _ in range(5):
            self.client.get("/admin/password_reset/direct/")

        self.assertEqual(self.client.get("/admin/password_reset/").status_code, 200)
```

- [ ] **Step 2: Lancer les tests pour vérifier qu'ils échouent**

Run : `cd ~/Documents/projet/porfolio && DATABASE_URL="sqlite:///tmp_test_portfolio.sqlite3" python3 manage.py test portfolio.tests.DirectPasswordResetRateLimitTests -v 2`

Attendu : échec de `test_sixth_direct_click_is_rate_limited` (302 au lieu de 429) et de `test_direct_and_form_share_the_limit` (302 au lieu de 429).

- [ ] **Step 3: Étendre le middleware**

Dans `portfolio/middleware.py`, après `ADMIN_RESET_PATH`, ajouter :

```python
ADMIN_RESET_DIRECT_PATH = "/admin/password_reset/direct/"
```

Puis remplacer le corps de `PasswordResetRateLimitMiddleware.__call__` par :

```python
    def __call__(self, request):
        is_reset_request = (
            request.method == "POST" and request.path == ADMIN_RESET_PATH
        ) or (
            request.method == "GET" and request.path == ADMIN_RESET_DIRECT_PATH
        )
        key = f"admin-reset:{_client_ip(request)}" if is_reset_request else None

        if is_reset_request and cache.get(key, 0) >= ADMIN_RESET_LIMIT:
            response = HttpResponse(
                "Trop de demandes de réinitialisation. Réessayez plus tard.",
                status=429,
            )
            response["Retry-After"] = str(ADMIN_RESET_WINDOW)
            return response

        response = self.get_response(request)

        if is_reset_request:
            # Toute demande compte, quel que soit le statut (anti-spam/anti-DoS).
            try:
                cache.incr(key)
            except ValueError:
                cache.set(key, 1, ADMIN_RESET_WINDOW)

        return response
```

- [ ] **Step 4: Lancer les tests de la tâche**

Run : `cd ~/Documents/projet/porfolio && DATABASE_URL="sqlite:///tmp_test_portfolio.sqlite3" python3 manage.py test portfolio.tests.DirectPasswordResetRateLimitTests -v 2`

Attendu : 3 tests OK.

- [ ] **Step 5: Lancer toute la suite**

Run : `cd ~/Documents/projet/porfolio && DATABASE_URL="sqlite:///tmp_test_portfolio.sqlite3" python3 manage.py test`

Attendu : `OK`, 46 tests.

- [ ] **Step 6: Commit**

```bash
cd ~/Documents/projet/porfolio
rm -f tmp_test_portfolio.sqlite3
git add portfolio/middleware.py portfolio/tests.py
git commit -m "feat: limite anti-spam partagee pour l'envoi direct"
```

---

### Task 3: Documentation, déploiement et vérification en production

**Files:**
- Modify: `README.md`
- Commit: `docs/superpowers/specs/2026-11-18-envoi-direct-reinitialisation-design.md`, `docs/superpowers/plans/2026-11-18-envoi-direct-reinitialisation.md`

**Interfaces:**
- Consumes: URL directe et limite de la Task 2.
- Produces: documentation et preuve de fonctionnement en production.

- [ ] **Step 1: Mettre à jour le README**

Remplacer la phrase de la section sécurité décrivant la récupération par email par :

> **Récupération de compte par email** : le lien « Mot de passe oublié ? » de la page de connexion envoie **directement** un email à l'adresse du compte administrateur, sans formulaire ni saisie. L'email contient un lien sécurisé à usage unique, valable 1 heure. L'envoi passe par l'**API HTTPS de Resend** (`django-anymail`) car Render (plan gratuit) bloque les ports SMTP ; la clé `RESEND_API_KEY` et l'expéditeur `DEFAULT_FROM_EMAIL` vivent uniquement en variables d'environnement. Limité à 5 demandes par heure et par IP, en partage avec le formulaire de secours `/admin/password_reset/`. En cas de téléphone 2FA perdu, l'accès se rétablit côté serveur : création d'un nouvel appareil TOTP via `manage.py shell` — aucune porte dérobée par email.

- [ ] **Step 2: Lancer toute la suite une dernière fois**

Run : `cd ~/Documents/projet/porfolio && DATABASE_URL="sqlite:///tmp_test_portfolio.sqlite3" python3 manage.py test`

Attendu : `OK`, 46 tests.

- [ ] **Step 3: Commit et push**

```bash
cd ~/Documents/projet/porfolio
rm -f tmp_test_portfolio.sqlite3
git add README.md docs/superpowers
git commit -m "docs: documente l'envoi direct du lien de reinitialisation"
git push origin main
```

- [ ] **Step 4: Attendre le déploiement Render**

Run : `export PATH="$HOME/.local/bin:$PATH"; render deploys list srv-dbud6hoae00c73e6eh80 -o json | head -40`

Attendu : dernier déploiement `live` sur le commit poussé.

- [ ] **Step 5: Vérifier le lien sur la page de connexion en production**

Run : `curl -s --max-time 90 https://portfolio-nl18.onrender.com/admin/login/ | grep -o '/admin/password_reset/direct/' | head -1`

Attendu : `/admin/password_reset/direct/`.

- [ ] **Step 6: Déclencher un envoi réel en production**

Run : `curl -s -o /dev/null -w "GET direct: HTTP %{http_code} -> %{redirect_url}\n" --max-time 120 https://portfolio-nl18.onrender.com/admin/password_reset/direct/`

Attendu : `HTTP 302 -> https://portfolio-nl18.onrender.com/admin/password_reset/done/`, puis réception de l'email par l'administrateur (à confirmer par l'utilisateur).
