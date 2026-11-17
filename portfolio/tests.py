import base64
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ContactMessage, Profile, Project, Skill

TINY_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)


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
