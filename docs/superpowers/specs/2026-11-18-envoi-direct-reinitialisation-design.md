# Envoi direct du lien de réinitialisation — Design

**Date :** 2026-11-18

## Intent

Quand l'administrateur clique sur « Mot de passe oublié ? », le site doit lui
envoyer immédiatement l'email de réinitialisation, sans lui demander de saisir
son adresse email.

## Pourquoi

La récupération existe déjà (Resend, lien valable 1 h, limite 5/h/IP), mais elle
passe par un formulaire. L'administrateur est unique et son adresse est déjà
connue du site : la saisie est une friction inutile.

## Goals

- Un seul clic sur le lien de connexion → email envoyé à l'adresse du compte
  administrateur.
- Aucune adresse email demandée ni exposée dans l'URL.
- Conserver le lien valable 1 heure et la limite de 5 demandes/h/IP.
- Laisser le formulaire existant accessible à `/admin/password_reset/` en
  secours.

## Non-goals

- Choisir un autre destinataire que le compte administrateur.
- Envoyer un code 2FA par email (la 2FA reste portée par TOTP).
- Ajouter une dépendance.

## Approaches

1. **Lien GET direct (retenu).** Le lien de connexion pointe vers une vue qui
   envoie l'email puis redirige vers « email envoyé ». Un clic, aucune saisie.
   Contrepartie : un robot peut déclencher un email, mais uniquement vers
   l'adresse admin et dans la limite de 5/h/IP.
2. **Page avec un bouton unique.** Pas de champ email mais un clic de plus ;
   évite l'effet de bord d'un GET. Non retenu : ne répond pas à « directement ».
3. **Auto-submit JavaScript.** Fragile, dépend de JavaScript, aucun avantage
   sur l'option 1. Écarté.

## Design retenu

- Nouvelle URL `/admin/password_reset/direct/`, nommée `admin_password_reset`,
  afin que le template de connexion de l'admin l'utilise automatiquement.
- Vue `direct_password_reset` dans `portfolio/views.py` :
  - accepte uniquement GET ;
  - prend le premier superutilisateur actif avec une adresse email ;
  - envoie via `PasswordResetForm` (mêmes templates et expiration que le
    formulaire actuel, donc via Resend) ;
  - redirige vers `password_reset_done` dans tous les cas, sans révéler s'il y a
    eu envoi ;
  - journalise un avertissement si aucun email exploitable n'existe.
- `PasswordResetRateLimitMiddleware` compte aussi les GET de cette URL dans le
  même compteur que les POST du formulaire (5/heure/IP).
- Le formulaire `/admin/password_reset/` reste branché et accessible.

## Contraintes

- Django 6.1, Resend/django-anymail déjà en place.
- Secrets uniquement en variables d'environnement.
- Textes d'interface en français.

## Risques acceptés

- Un préchargeur de lien peut envoyer un email : plafonné à 5/h/IP et dirigé
  uniquement vers l'administrateur.
- Si le compte admin n'a pas d'adresse valide, aucun email ne part ; le cas est
  journalisé et testé.

## Fichiers touchés

- `portfolio/views.py`
- `config/urls.py`
- `portfolio/middleware.py`
- `portfolio/tests.py`
- `README.md`
