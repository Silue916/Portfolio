import base64
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .models import Certificate, ContactMessage, Profile, Project, Skill

TINY_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_api_contact_rate_limits_after_five_messages_from_same_ip(self):
        payload = {
            "name": "Camille",
            "email": "camille@example.com",
            "subject": "Collaboration",
            "message": "Bonjour !",
        }

        for _ in range(5):
            response = self.client.post(
                "/api/contact/", data=json.dumps(payload), content_type="application/json"
            )
            self.assertEqual(response.status_code, 201)

        response = self.client.post(
            "/api/contact/", data=json.dumps(payload), content_type="application/json"
        )

        self.assertEqual(response.status_code, 429)
        self.assertFalse(response.json()["ok"])
        self.assertEqual(ContactMessage.objects.count(), 5)

    def test_api_contact_honeypot_does_not_consume_rate_limit(self):
        spam = {
            "name": "Robot",
            "email": "robot@example.com",
            "subject": "Spam",
            "message": "Achetez mes chaussures",
            "website": "http://spam.example",
        }
        valid = {
            "name": "Camille",
            "email": "camille@example.com",
            "subject": "Collaboration",
            "message": "Bonjour !",
        }

        for _ in range(5):
            self.assertEqual(
                self.client.post(
                    "/api/contact/", data=json.dumps(spam), content_type="application/json"
                ).status_code,
                201,
            )

        response = self.client.post(
            "/api/contact/", data=json.dumps(valid), content_type="application/json"
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_api_profile_returns_profile_fields_as_json(self):
        Profile.objects.create(name="Camille", role="Développeuse web", theme="violet")

        response = self.client.get("/api/profile/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        data = response.json()
        self.assertEqual(data["name"], "Camille")
        self.assertEqual(data["role"], "Développeuse web")
        self.assertEqual(data["theme"], "violet")
        self.assertIsNone(data["photo"])

    def test_api_profile_photo_is_an_absolute_url(self):
        photo = SimpleUploadedFile(
            "portrait.png", base64.b64decode(TINY_PNG), content_type="image/png"
        )
        Profile.objects.create(name="Camille", photo=photo)

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.get("/api/profile/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.json()["photo"].startswith("http://testserver/media/profile/")
        )

    def test_api_projects_returns_projects_in_order_with_technology_list(self):
        Project.objects.create(title="Second", summary="b", order=2)
        Project.objects.create(
            title="Premier",
            summary="a",
            technologies="Django, React",
            featured=True,
            order=1,
        )

        response = self.client.get("/api/projects/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        data = response.json()
        self.assertEqual([project["title"] for project in data], ["Premier", "Second"])
        self.assertEqual(data[0]["technologies"], ["Django", "React"])
        self.assertTrue(data[0]["featured"])
        self.assertFalse(data[1]["featured"])

    def test_api_skills_returns_skills_with_proficiency(self):
        Skill.objects.create(name="Django", category="backend", proficiency=80)

        response = self.client.get("/api/skills/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data, [
            {
                "name": "Django",
                "category": "backend",
                "category_label": "Back-end",
                "proficiency": 80,
            }
        ])

    def test_api_contact_saves_valid_message(self):
        response = self.client.post(
            "/api/contact/",
            data=json.dumps({
                "name": "Camille",
                "email": "camille@example.com",
                "subject": "Collaboration",
                "message": "Bonjour !",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_api_contact_rejects_invalid_payload_with_field_errors(self):
        response = self.client.post(
            "/api/contact/",
            data=json.dumps({"email": "pas-un-email", "message": ""}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data["ok"])
        self.assertIn("email", data["errors"])
        self.assertIn("message", data["errors"])
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_api_contact_honeypot_fills_are_silently_accepted_without_saving(self):
        response = self.client.post(
            "/api/contact/",
            data=json.dumps({
                "name": "Robot",
                "email": "robot@example.com",
                "subject": "Spam",
                "message": "Achetez mes chaussures",
                "website": "http://spam.example",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(ContactMessage.objects.count(), 0)


class MediaServingTests(TestCase):
    def test_media_file_served_even_when_debug_is_disabled(self):
        with tempfile.TemporaryDirectory() as media_root:
            profile_dir = Path(media_root) / "profile"
            profile_dir.mkdir()
            (profile_dir / "portrait-test.png").write_bytes(base64.b64decode(TINY_PNG))

            with override_settings(
                DEBUG=False,
                ALLOWED_HOSTS=["testserver"],
                MEDIA_ROOT=Path(media_root),
                MEDIA_URL="/media/",
            ):
                response = self.client.get("/media/profile/portrait-test.png")

        self.assertEqual(response.status_code, 200)


class FaviconTests(TestCase):
    def test_favicon_served_at_root_even_when_debug_is_disabled(self):
        with override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"]):
            response = self.client.get("/favicon.ico")

        self.assertEqual(response.status_code, 200)

    def test_apple_touch_icon_served_at_root_even_when_debug_is_disabled(self):
        with override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"]):
            response = self.client.get("/apple-touch-icon.png")

        self.assertEqual(response.status_code, 200)

    def test_apple_touch_icon_precomposed_served_at_root_even_when_debug_is_disabled(self):
        with override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"]):
            response = self.client.get("/apple-touch-icon-precomposed.png")

        self.assertEqual(response.status_code, 200)

    def test_homepage_declares_icon_links(self):
        Profile.objects.create(name="Camille", role="Développeuse web")

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'rel="icon"')
        self.assertContains(response, 'rel="apple-touch-icon"')


class SecurityHeadersTests(TestCase):
    def test_homepage_sets_content_security_policy(self):
        response = self.client.get(reverse("home"))

        self.assertIn("Content-Security-Policy", response.headers)
        policy = response.headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)

    def test_homepage_sets_permissions_policy(self):
        response = self.client.get(reverse("home"))

        self.assertIn("Permissions-Policy", response.headers)
        policy = response.headers["Permissions-Policy"]
        self.assertIn("camera=()", policy)
        self.assertIn("microphone=()", policy)

    def test_pages_cannot_be_embedded_in_frames_anywhere(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

    def test_responses_set_nosniff(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")


class AdminLoginRateLimitTests(TestCase):
    def _post_login(self, password="mot-de-passe-faux"):
        return self.client.post(
            "/admin/login/", {"username": "Silue916", "password": password}
        )

    def test_sixth_failed_attempt_is_rate_limited(self):
        cache.clear()
        for _ in range(5):
            self.assertEqual(self._post_login().status_code, 200)

        response = self._post_login()

        self.assertEqual(response.status_code, 429)

    def test_password_prompt_step_does_not_consume_the_budget(self):
        """La page « entrez votre code » (mot de passe correct) n'épuise pas la limite."""
        cache.clear()
        get_user_model().objects.create_superuser(
            "Silue916", "admin@example.com", "MotDePasse!42"
        )

        # Mot de passe correct sans code : la page demande simplement le code.
        prompt = self.client.post(
            "/admin/login/", {"username": "Silue916", "password": "MotDePasse!42"}
        )
        self.assertEqual(prompt.status_code, 200)

        # Cinq vrais échecs de mot de passe restent possibles.
        for _ in range(5):
            self.assertEqual(self._post_login().status_code, 200)

        # Le sixième vrai échec est bloqué.
        self.assertEqual(self._post_login().status_code, 429)

    def test_successful_login_resets_the_counter(self):
        from django_otp.plugins.otp_static.models import StaticDevice, StaticToken

        cache.clear()
        get_user_model().objects.create_superuser(
            "Silue916", "admin@example.com", "MotDePasse!42"
        )
        user = get_user_model().objects.get(username="Silue916")
        device = StaticDevice.objects.create(user=user, name="Secours", confirmed=True)
        StaticToken.objects.create(device=device, token="SECOURS1234567")

        # Quatre vrais échecs de mot de passe.
        for _ in range(4):
            self.assertEqual(self._post_login().status_code, 200)

        # Connexion complète réussie : le compteur repart de zéro.
        response = self.client.post(
            "/admin/login/",
            {
                "username": "Silue916",
                "password": "MotDePasse!42",
                "otp_device": device.persistent_id,
                "otp_token": "SECOURS1234567",
            },
        )
        self.assertEqual(response.status_code, 302)

        # Les cinq échecs suivants sont de nouveaux possibles.
        for _ in range(5):
            self.assertEqual(self._post_login().status_code, 200)

        self.assertEqual(self._post_login().status_code, 429)


class ApiContactOriginTests(TestCase):
    def setUp(self):
        cache.clear()

    def _post(self, **extra):
        payload = {
            "name": "Camille",
            "email": "camille@example.com",
            "subject": "Collaboration",
            "message": "Bonjour !",
        }
        return self.client.post(
            "/api/contact/", data=json.dumps(payload), content_type="application/json", **extra
        )

    def test_cross_site_origin_is_rejected(self):
        response = self._post(HTTP_ORIGIN="https://site-malveillant.example")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_same_origin_is_accepted(self):
        response = self._post(HTTP_ORIGIN="http://testserver")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_request_without_origin_header_is_accepted(self):
        # Clients non navigateurs (curl, scripts) : pas d'en-tête Origin.
        response = self._post()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(ContactMessage.objects.count(), 1)


class AdminTwoFactorTests(TestCase):
    """L'admin n'est accessible qu'après un second facteur (django-otp)."""

    def setUp(self):
        cache.clear()
        get_user_model().objects.create_superuser(
            "Silue916", "admin@example.com", "MotDePasse!42"
        )

    def _login_password_only(self):
        return self.client.post(
            "/admin/login/", {"username": "Silue916", "password": "MotDePasse!42"}
        )

    def test_password_alone_does_not_grant_admin_access(self):
        self._login_password_only()

        response = self.client.get("/admin/", follow=True)

        self.assertContains(response, "Connexion | Site d’administration de Django")

    def test_password_alone_prompts_for_a_token(self):
        response = self._login_password_only()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="otp_token"')

    def test_full_login_with_static_token_grants_admin_access(self):
        from django_otp.plugins.otp_static.models import StaticDevice, StaticToken

        user = get_user_model().objects.get(username="Silue916")
        device = StaticDevice.objects.create(user=user, name="Secours", confirmed=True)
        StaticToken.objects.create(device=device, token="SECOURS1234567")

        response = self.client.post(
            "/admin/login/",
            {
                "username": "Silue916",
                "password": "MotDePasse!42",
                "otp_device": device.persistent_id,
                "otp_token": "SECOURS1234567",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_totp_device_is_accepted(self):
        from django_otp.oath import totp
        from django_otp.plugins.otp_totp.models import TOTPDevice

        user = get_user_model().objects.get(username="Silue916")
        TOTPDevice.objects.create(user=user, name="Téléphone", confirmed=True)
        device = user.totpdevice_set.get()
        token = totp(device.bin_key)

        response = self.client.post(
            "/admin/login/",
            {
                "username": "Silue916",
                "password": "MotDePasse!42",
                "otp_device": device.persistent_id,
                "otp_token": str(token),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_browser_like_login_selects_device_from_page(self):
        """Un navigateur choisit l'appareil dans la liste rendue par la page."""
        import re

        from django_otp.plugins.otp_static.models import StaticDevice, StaticToken

        user = get_user_model().objects.get(username="Silue916")
        device = StaticDevice.objects.create(user=user, name="Secours", confirmed=True)
        StaticToken.objects.create(device=device, token="SECOURS1234567")

        response = self._login_password_only()
        self.assertEqual(response.status_code, 200)
        match = re.search(r'<option value="([^"]+)">Secours</option>', response.content.decode())
        self.assertIsNotNone(
            match, "La liste des appareils 2FA n'est pas rendue après le mot de passe."
        )

        response = self.client.post(
            "/admin/login/",
            {
                "username": "Silue916",
                "password": "MotDePasse!42",
                "otp_device": match.group(1),
                "otp_token": "SECOURS1234567",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)


class AdminPasswordResetRateLimitTests(TestCase):
    """La récupération par email est protégée contre le spam."""

    def _post_reset(self, email="foungnigueyayasilue916@gmail.com"):
        return self.client.post("/admin/password_reset/", {"email": email})

    def test_sixth_reset_request_is_rate_limited(self):
        cache.clear()
        for _ in range(5):
            self.assertEqual(self._post_reset().status_code, 302)

        self.assertEqual(self._post_reset().status_code, 429)

    def test_get_page_stays_available_when_limited(self):
        cache.clear()
        for _ in range(5):
            self._post_reset()

        self.assertEqual(self.client.get("/admin/password_reset/").status_code, 200)

    def test_invalid_email_requests_also_count(self):
        """Toute demande compte, même rejetée par le formulaire (anti-spam)."""
        cache.clear()
        for _ in range(5):
            self.assertEqual(self._post_reset("pas-un-email").status_code, 200)

        self.assertEqual(self._post_reset("pas-un-email").status_code, 429)

    def test_reset_email_is_sent_to_the_admin_address(self):
        cache.clear()
        get_user_model().objects.create_superuser(
            "Silue916", "foungnigueyayasilue916@gmail.com", "MotDePasse!42"
        )

        from django.core import mail

        response = self._post_reset("foungnigueyayasilue916@gmail.com")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["foungnigueyayasilue916@gmail.com"])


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

        with self.assertLogs("portfolio.views", level="WARNING") as logs:
            response = self.client.get("/admin/password_reset/direct/")

        self.assertRedirects(response, "/admin/password_reset/done/")
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn("Aucun superutilisateur", logs.output[0])

    def test_invalid_admin_email_sends_nothing(self):
        self.admin.email = "pas-un-email"
        self.admin.save()

        with self.assertLogs("portfolio.views", level="WARNING") as logs:
            response = self.client.get("/admin/password_reset/direct/")

        self.assertRedirects(response, "/admin/password_reset/done/")
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn("Adresse email administrateur invalide", logs.output[0])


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

    def test_spoofed_forwarded_for_does_not_bypass_limit(self):
        """L'IP Cloudflare (non falsifiable) prime sur le X-Forwarded-For client."""
        for i in range(5):
            self.assertEqual(
                self.client.get(
                    "/admin/password_reset/direct/",
                    HTTP_X_FORWARDED_FOR=f"10.0.0.{i}",
                    HTTP_CF_CONNECTING_IP="203.0.113.7",
                ).status_code,
                302,
            )

        response = self.client.get(
            "/admin/password_reset/direct/",
            HTTP_X_FORWARDED_FOR="10.0.0.99",
            HTTP_CF_CONNECTING_IP="203.0.113.7",
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(len(mail.outbox), 5)

    def test_forwarded_for_prefix_does_not_bypass_limit(self):
        """Sans en-tête Cloudflare, seule la valeur ajoutée par le proxy compte."""
        for i in range(5):
            self.assertEqual(
                self.client.get(
                    "/admin/password_reset/direct/",
                    HTTP_X_FORWARDED_FOR=f"10.0.0.{i}, 203.0.113.8",
                ).status_code,
                302,
            )

        response = self.client.get(
            "/admin/password_reset/direct/",
            HTTP_X_FORWARDED_FOR="10.0.0.99, 203.0.113.8",
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(len(mail.outbox), 5)


class AccountRecoverySettingsTests(SimpleTestCase):
    def test_reset_link_expires_after_one_hour(self):
        from django.conf import settings

        self.assertEqual(settings.PASSWORD_RESET_TIMEOUT, 3600)

    def test_email_is_sent_through_resend_api(self):
        """L'envoi passe par l'API HTTPS Resend (SMTP bloqué sur Render)."""
        import os

        from django.conf import settings

        self.assertIn("RESEND_API_KEY", settings.ANYMAIL)
        self.assertEqual(
            settings.ANYMAIL["RESEND_API_KEY"], os.environ.get("RESEND_API_KEY", "")
        )
        self.assertIn("onboarding@resend.dev", settings.DEFAULT_FROM_EMAIL)
        self.assertEqual(settings.EMAIL_TIMEOUT, 10)


class PortfolioHomeTests(TestCase):
    def test_homepage_renders_profile_and_content(self):
        Profile.objects.create(name="Camille", skills_intro="Mes outils créatifs")
        Project.objects.create(title="Projet test", summary="Une réalisation")
        Skill.objects.create(name="Django")

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Camille")
        self.assertContains(response, "Projet test")
        self.assertContains(response, "Django")
        self.assertContains(response, "Mes outils créatifs")

    def test_homepage_displays_profile_photo_and_personality(self):
        photo = SimpleUploadedFile(
            "portrait.png",
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
            ),
            content_type="image/png",
        )
        Profile.objects.create(name="Camille", photo=photo, personality="Curieuse et créative.")

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Photo de Camille")
        self.assertContains(response, "Curieuse et créative.")
        self.assertContains(response, 'data-orbit-label="-135">créativité')
        self.assertContains(response, 'data-orbit-label="30">curiosité')
        self.assertContains(response, 'data-orbit-label="120">code')

    def test_valid_contact_message_is_saved_and_redirected(self):
        response = self.client.post(
            reverse("home"),
            {
                "name": "Camille",
                "email": "camille@example.com",
                "subject": "Collaboration",
                "message": "Bonjour, parlons de ce projet.",
            },
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_invalid_contact_message_is_not_saved(self):
        response = self.client.post(
            reverse("home"),
            {
                "name": "",
                "email": "adresse-invalide",
                "subject": "Question",
                "message": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertTrue(response.context["form"].errors)


class CertificateTests(TestCase):
    def test_homepage_displays_certificates_with_category(self):
        Certificate.objects.create(
            title="Networking Basics", category="reseaux", order=1
        )

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Certificats")
        self.assertContains(response, "Networking Basics")
        self.assertContains(response, "Réseaux &amp; IoT")

    def test_seeded_content_has_fifteen_certificates(self):
        self.assertEqual(Certificate.objects.count(), 15)
        self.assertTrue(
            Certificate.objects.filter(title="Networking Basics").exists()
        )

    def test_certificate_with_pdf_is_clickable(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=Path(media_root), MEDIA_URL="/media/"):
                certificate = Certificate.objects.get(title="Networking Basics")
                certificate.pdf.save(
                    "networking-basics.pdf",
                    SimpleUploadedFile(
                        "networking-basics.pdf",
                        b"%PDF-1.4 certificat",
                        content_type="application/pdf",
                    ),
                    save=True,
                )
                response = self.client.get(reverse("home"))

        self.assertContains(response, "Voir le certificat")
        self.assertContains(
            response, reverse("certificate-viewer", args=[certificate.pk])
        )
        self.assertNotContains(response, "/media/certificates/")

    def test_certificate_viewer_has_obvious_back_button(self):
        # Sur iPhone, le PDF seul ne laisse aucun retour visible :
        # la visionneuse garde un bouton retour vers les certificats.
        certificate = Certificate.objects.get(title="Networking Basics")
        response = self.client.get(
            reverse("certificate-viewer", args=[certificate.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "← Retour au portfolio")
        self.assertContains(response, f'href="{reverse("home")}#certificats"')
        self.assertContains(response, "Networking Basics")
        self.assertContains(
            response, reverse("certificate-pdf", args=[certificate.pk])
        )
        self.assertContains(
            response, reverse("certificate-preview", args=[certificate.pk])
        )
        preview = self.client.get(
            reverse("certificate-preview", args=[certificate.pk])
        )
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview["Content-Type"], "image/jpeg")
        response = self.client.get(
            reverse("certificate-viewer", args=[999999])
        )
        self.assertEqual(response.status_code, 404)

    def test_homepage_links_fifteen_certificates_to_pdf_view(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.content.count(b'href="/certificats/'), 15)
        self.assertNotContains(response, "res.cloudinary.com")

    def test_certificate_pdf_view_serves_stored_pdf_inline(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=Path(media_root), MEDIA_URL="/media/"):
                certificate = Certificate.objects.create(
                    title="Certificat Stockage", category="autre"
                )
                certificate.pdf.save(
                    "stockage.pdf",
                    SimpleUploadedFile(
                        "stockage.pdf", b"%PDF-1.4 stocke",
                        content_type="application/pdf",
                    ),
                    save=True,
                )
                response = self.client.get(
                    reverse("certificate-pdf", args=[certificate.pk])
                )
                content = b"".join(response.streaming_content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("inline", response["Content-Disposition"])
        self.assertTrue(content.startswith(b"%PDF"))

    def test_certificate_pdf_view_falls_back_to_versioned_pdf(self):
        # Sans PDF en stockage (cas Cloudinary restreint en production),
        # le fichier versionné du dépôt est servi.
        certificate = Certificate.objects.get(title="Networking Basics")
        certificate.pdf = ""
        certificate.save(update_fields=["pdf"])
        response = self.client.get(
            reverse("certificate-pdf", args=[certificate.pk])
        )
        content = b"".join(response.streaming_content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("inline", response["Content-Disposition"])
        self.assertTrue(content.startswith(b"%PDF"))
        self.assertGreater(len(content), 10000)

    def test_certificate_pdf_view_404_when_absent(self):
        certificate = Certificate.objects.create(
            title="Sans PDF", category="autre"
        )
        response = self.client.get(
            reverse("certificate-pdf", args=[certificate.pk])
        )
        self.assertEqual(response.status_code, 404)
        response = self.client.get(
            reverse("certificate-pdf", args=[999999])
        )
        self.assertEqual(response.status_code, 404)

    def test_versioned_certificate_pdfs_cover_the_fifteen_titles(self):
        from .certificate_import import CERTIFICATE_FILES, DATA_DIR

        self.assertEqual(len(CERTIFICATE_FILES), 15)
        self.assertEqual(
            set(CERTIFICATE_FILES),
            set(Certificate.objects.values_list("title", flat=True)),
        )
        for filename in CERTIFICATE_FILES.values():
            path = DATA_DIR / filename
            self.assertTrue(path.exists(), filename)
            self.assertTrue(path.read_bytes()[:4] == b"%PDF", filename)


class CvDownloadTests(TestCase):
    def test_cv_download_returns_pdf_with_profile(self):
        Profile.objects.create(name="Camille Martin", role="Développeuse web")
        Skill.objects.create(name="Django", proficiency=80)
        Project.objects.create(title="Projet CV", summary="Résumé")
        Certificate.objects.create(title="Networking Basics", category="reseaux")

        response = self.client.get(reverse("download-cv"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_cv_pdf_carries_portfolio_qr_code(self):
        from .cv import PORTFOLIO_URL, _qr_reader, build_cv_pdf

        self.assertIsNotNone(_qr_reader())
        Profile.objects.create(name="Camille Martin", role="Digitalisation")
        pdf = build_cv_pdf(Profile.objects.first(), [], [], [])
        self.assertTrue(pdf.startswith(b"%PDF"))
        # Le QR est cliquable : l'annotation de lien porte l'URL du portfolio.
        self.assertIn(PORTFOLIO_URL.encode(), pdf)

    def test_homepage_shows_cv_download_button(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Télécharger mon CV")
        self.assertContains(response, reverse("download-cv"))


class ContactNotificationTests(TestCase):
    def setUp(self):
        cache.clear()

    def _post_home(self):
        return self.client.post(
            reverse("home"),
            {
                "name": "Camille",
                "email": "camille@example.com",
                "subject": "Collaboration",
                "message": "Bonjour, parlons de ce projet.",
            },
        )

    @override_settings(CONTACT_NOTIFICATION_EMAIL="admin@example.com")
    def test_home_contact_sends_notification_when_configured(self):
        response = self._post_home()

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["admin@example.com"])
        self.assertEqual(mail.outbox[0].reply_to, ["camille@example.com"])
        self.assertIn("Collaboration", mail.outbox[0].subject)

    @override_settings(CONTACT_NOTIFICATION_EMAIL="admin@example.com")
    def test_api_contact_sends_notification_when_configured(self):
        response = self.client.post(
            "/api/contact/",
            data=json.dumps({
                "name": "Camille",
                "email": "camille@example.com",
                "subject": "Collaboration",
                "message": "Bonjour !",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(CONTACT_NOTIFICATION_EMAIL="")
    def test_no_notification_when_not_configured(self):
        self._post_home()

        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(CONTACT_NOTIFICATION_EMAIL="admin@example.com")
    def test_notification_failure_does_not_lose_the_message(self):
        with patch(
            "portfolio.notifications.EmailMessage.send",
            side_effect=OSError("réseau indisponible"),
        ):
            response = self._post_home()

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(ContactMessage.objects.count(), 1)


class HomeContactAntiSpamTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_honeypot_is_silently_accepted_without_saving(self):
        response = self.client.post(
            reverse("home"),
            {
                "name": "Robot",
                "email": "robot@example.com",
                "subject": "Spam",
                "message": "Achetez mes chaussures",
                "website": "http://spam.example",
            },
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_home_form_rate_limits_after_five_messages_from_same_ip(self):
        payload = {
            "name": "Camille",
            "email": "camille@example.com",
            "subject": "Collaboration",
            "message": "Bonjour !",
        }
        for _ in range(5):
            self.client.post(reverse("home"), payload)

        self.client.post(reverse("home"), payload)

        self.assertEqual(ContactMessage.objects.count(), 5)

    def test_api_contact_spoofed_forwarded_for_does_not_bypass_limit(self):
        payload = {
            "name": "Camille",
            "email": "camille@example.com",
            "subject": "Collaboration",
            "message": "Bonjour !",
        }
        for i in range(5):
            response = self.client.post(
                "/api/contact/",
                data=json.dumps(payload),
                content_type="application/json",
                HTTP_X_FORWARDED_FOR=f"10.0.0.{i}, 203.0.113.8",
            )
            self.assertEqual(response.status_code, 201)

        response = self.client.post(
            "/api/contact/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_FORWARDED_FOR="10.0.0.99, 203.0.113.8",
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), 5)


class CloudinaryStorageSettingsTests(TestCase):
    """Le stockage des médias bascule sur Cloudinary uniquement si
    CLOUDINARY_URL est définie ; sinon, disque local inchangé.

    Les settings sont relus dans un sous-processus pour tester les deux
    configurations sans appel réseau (fausse URL Cloudinary).
    """

    def _load_settings(self, cloudinary_url=None):
        env = dict(os.environ)
        env.pop("CLOUDINARY_URL", None)
        if cloudinary_url:
            env["CLOUDINARY_URL"] = cloudinary_url
        env["DATABASE_URL"] = "sqlite:///db.sqlite3"
        env["DJANGO_DEBUG"] = "1"
        env["DJANGO_SECRET_KEY"] = "test-only"
        script = (
            "import django, json;"
            "django.setup();"
            "from django.conf import settings;"
            "from django.core.files.storage import storages;"
            "print(json.dumps({"
            "'default_backend': settings.STORAGES['default']['BACKEND'],"
            "'staticfiles_backend': settings.STORAGES['staticfiles']['BACKEND'],"
            "'cloudinary_app_installed': 'cloudinary_storage' in settings.INSTALLED_APPS,"
            "'photo_url': storages['default'].url('profile/photo.jpg'),"
            "}))"
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parent.parent,
            env={**env, "DJANGO_SETTINGS_MODULE": "config.settings"},
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])

    def test_without_cloudinary_url_media_stays_on_local_disk(self):
        config = self._load_settings()

        self.assertEqual(
            config["default_backend"],
            "django.core.files.storage.FileSystemStorage",
        )
        self.assertFalse(config["cloudinary_app_installed"])
        self.assertEqual(config["photo_url"], "/media/profile/photo.jpg")
        self.assertIn("whitenoise", config["staticfiles_backend"])

    def test_with_cloudinary_url_media_uses_cloudinary(self):
        config = self._load_settings(
            "cloudinary://123456789012345:fake-secret@demo-cloud"
        )

        self.assertEqual(
            config["default_backend"],
            "cloudinary_storage.storage.MediaCloudinaryStorage",
        )
        self.assertTrue(config["cloudinary_app_installed"])
        self.assertTrue(
            config["photo_url"].startswith(
                "https://res.cloudinary.com/demo-cloud/image/upload/"
            )
        )
        self.assertIn("profile/photo.jpg", config["photo_url"])
        # Les statiques restent gérés par WhiteNoise, pas Cloudinary.
        self.assertIn("whitenoise", config["staticfiles_backend"])

    def test_csp_allows_cloudinary_images(self):
        response = self.client.get(reverse("home"))

        self.assertIn(
            "img-src 'self' data: https://res.cloudinary.com",
            response.headers["Content-Security-Policy"],
        )
