"""CV PDF généré depuis les données du portfolio (toujours à jour).

Aucun fait inventé : uniquement profil, compétences, projets et
certificats présents en base. L'e-mail n'apparaît que s'il est déjà
renseigné (donc public) dans le profil.
"""

import io

from django.http import HttpResponse
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .models import Certificate, Profile, Project, Skill

CREAM = (0.969, 0.949, 0.906)
GREEN = (0.070, 0.208, 0.141)
GREEN_2 = (0.114, 0.290, 0.196)
GOLD = (0.725, 0.541, 0.184)
GOLD_SOFT = (0.851, 0.725, 0.416)
INK = (0.110, 0.169, 0.129)
MUTED = (0.365, 0.416, 0.373)


def _wrap(pdf, text, font, size, max_width):
    words, lines, current = str(text).split(), [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if pdf.stringWidth(trial, font, size) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _photo_reader(profile):
    if not profile or not profile.photo:
        return None
    try:
        from PIL import Image

        with profile.photo.open("rb") as handle:
            image = Image.open(io.BytesIO(handle.read())).convert("RGB")
        width, height = image.size
        side = min(width, int(height * 0.72))
        left = (width - side) // 2
        top = int(height * 0.30)
        image = image.crop((left, top, left + side, top + side))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=88)
        buffer.seek(0)
        return ImageReader(buffer)
    except Exception:
        return None


def build_cv_pdf(profile, projects, skills, certificates):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    sidebar = 62 * mm

    pdf.setFillColorRGB(*CREAM)
    pdf.rect(0, 0, width, height, stroke=0, fill=1)
    pdf.setFillColorRGB(*GREEN)
    pdf.rect(0, 0, sidebar, height, stroke=0, fill=1)
    pdf.setFillColorRGB(*GOLD)
    pdf.rect(sidebar, 0, 1.2 * mm, height, stroke=0, fill=1)

    name = profile.name if profile else "Portfolio"
    role = profile.role if profile else ""

    # --- Colonne latérale ---
    y = height - 16 * mm
    photo = _photo_reader(profile)
    if photo:
        size = 40 * mm
        x = (sidebar - size) / 2
        pdf.saveState()
        clip = pdf.beginPath()
        clip.roundRect(x, y - size, size, size, 6 * mm)
        pdf.clipPath(clip, stroke=0, fill=0)
        pdf.drawImage(photo, x, y - size, size, size, preserveAspectRatio=True, mask="auto")
        pdf.restoreState()
        pdf.setStrokeColorRGB(*GOLD_SOFT)
        pdf.setLineWidth(1.1)
        pdf.roundRect(x, y - size, size, size, 6 * mm, stroke=1, fill=0)
        y -= size + 10 * mm

    pdf.setFillColorRGB(*CREAM)
    for line in _wrap(pdf, name, "Times-Bold", 19, sidebar - 14 * mm):
        pdf.setFont("Times-Bold", 19)
        pdf.drawCentredString(sidebar / 2, y, line)
        y -= 7.5 * mm
    if role:
        pdf.setFillColorRGB(*GOLD_SOFT)
        pdf.setFont("Times-Italic", 11.5)
        for line in _wrap(pdf, role, "Times-Italic", 11.5, sidebar - 14 * mm):
            pdf.drawCentredString(sidebar / 2, y, line)
            y -= 5.5 * mm
    y -= 4 * mm

    contacts = []
    if profile and profile.email:
        contacts.append(profile.email)
    if profile and profile.location:
        contacts.append(profile.location)
    if profile and profile.github_url:
        contacts.append(profile.github_url.replace("https://", ""))
    if profile and profile.linkedin_url:
        contacts.append(profile.linkedin_url.replace("https://", ""))
    pdf.setFillColorRGB(*CREAM)
    pdf.setFont("Helvetica", 8.2)
    for contact in contacts:
        for line in _wrap(pdf, contact, "Helvetica", 8.2, sidebar - 14 * mm):
            pdf.drawCentredString(sidebar / 2, y, line)
            y -= 4.4 * mm
    if contacts:
        y -= 5 * mm

    if skills:
        pdf.setFillColorRGB(*GOLD_SOFT)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(8 * mm, y, "COMPÉTENCES")
        y -= 3 * mm
        pdf.setStrokeColorRGB(*GOLD)
        pdf.line(8 * mm, y, sidebar - 8 * mm, y)
        y -= 7 * mm
        for skill in skills:
            pdf.setFillColorRGB(*CREAM)
            pdf.setFont("Helvetica", 8.6)
            pdf.drawString(8 * mm, y, skill.name)
            pdf.setFillColorRGB(*GOLD_SOFT)
            pdf.drawRightString(sidebar - 8 * mm, y, f"{skill.proficiency} %")
            y -= 3.4 * mm
            pdf.setFillColorRGB(0.16, 0.30, 0.22)
            pdf.roundRect(8 * mm, y, sidebar - 16 * mm, 1.7 * mm, 0.85 * mm, stroke=0, fill=1)
            pdf.setFillColorRGB(*GOLD)
            pdf.roundRect(
                8 * mm, y, (sidebar - 16 * mm) * skill.proficiency / 100,
                1.7 * mm, 0.85 * mm, stroke=0, fill=1,
            )
            y -= 6.4 * mm

    # --- Colonne principale ---
    x = sidebar + 12 * mm
    max_width = width - x - 14 * mm
    y = height - 18 * mm

    def heading(title):
        nonlocal y
        pdf.setFillColorRGB(*GOLD)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(x, y, title.upper())
        y -= 3 * mm
        pdf.setStrokeColorRGB(*GOLD)
        pdf.setLineWidth(0.9)
        pdf.line(x, y, x + 16 * mm, y)
        y -= 7 * mm

    def body(text, size=9.6, leading=4.8 * mm, color=INK, font="Helvetica"):
        nonlocal y
        pdf.setFillColorRGB(*color)
        pdf.setFont(font, size)
        for paragraph in str(text).split("\n"):
            for line in _wrap(pdf, paragraph, font, size, max_width):
                pdf.drawString(x, y, line)
                y -= leading
        y -= 2 * mm

    if profile and (profile.tagline or profile.about):
        heading("Profil")
        if profile.tagline:
            body(profile.tagline, size=10.4, font="Times-Italic", color=GREEN_2)
        if profile.about:
            body(profile.about)
        if profile.personality:
            body(profile.personality, size=9.2, color=MUTED, font="Helvetica-Oblique")
        y -= 3 * mm

    if projects:
        heading("Projets")
        for project in projects:
            pdf.setFillColorRGB(*GREEN)
            pdf.setFont("Times-Bold", 12.5)
            for line in _wrap(pdf, project.title, "Times-Bold", 12.5, max_width):
                pdf.drawString(x, y, line)
                y -= 5.4 * mm
            if project.summary:
                body(project.summary, size=9.4, color=MUTED)
            if project.technologies:
                body(project.technologies, size=8.4, color=GOLD, font="Helvetica-Bold")
            if project.project_url:
                body(project.project_url.replace("https://", ""), size=8.4, color=MUTED)
            y -= 2.5 * mm

    if certificates:
        if y < 150 * mm:
            pdf.showPage()
            pdf.setFillColorRGB(*CREAM)
            pdf.rect(0, 0, width, height, stroke=0, fill=1)
            pdf.setFillColorRGB(*GREEN)
            pdf.rect(0, 0, sidebar, height, stroke=0, fill=1)
            pdf.setFillColorRGB(*GOLD)
            pdf.rect(sidebar, 0, 1.2 * mm, height, stroke=0, fill=1)
            y = height - 18 * mm
        heading("Certificats")
        categories = dict(Certificate.CATEGORY_CHOICES)
        current = None
        for certificate in certificates:
            if y < 22 * mm:
                pdf.showPage()
                pdf.setFillColorRGB(*CREAM)
                pdf.rect(0, 0, width, height, stroke=0, fill=1)
                pdf.setFillColorRGB(*GREEN)
                pdf.rect(0, 0, sidebar, height, stroke=0, fill=1)
                pdf.setFillColorRGB(*GOLD)
                pdf.rect(sidebar, 0, 1.2 * mm, height, stroke=0, fill=1)
                y = height - 18 * mm
                current = None
            if certificate.category != current:
                current = certificate.category
                pdf.setFillColorRGB(*GREEN_2)
                pdf.setFont("Helvetica-Bold", 9)
                pdf.drawString(x, y, categories.get(current, current))
                y -= 5 * mm
            pdf.setFillColorRGB(*GOLD)
            pdf.setFont("Helvetica", 9.4)
            pdf.drawString(x, y, "•")
            pdf.setFillColorRGB(*INK)
            lines = _wrap(pdf, certificate.title, "Helvetica", 9.4, max_width - 7 * mm)
            for line in lines:
                pdf.drawString(x + 6 * mm, y, line)
                y -= 4.8 * mm
            y -= 1.2 * mm

    pdf.setFillColorRGB(*MUTED)
    pdf.setFont("Helvetica-Oblique", 7.6)
    pdf.drawRightString(width - 14 * mm, 12 * mm, "CV généré depuis le portfolio en ligne")

    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


def download_cv(request):
    profile = Profile.objects.first()
    pdf_bytes = build_cv_pdf(
        profile,
        list(Project.objects.all()),
        list(Skill.objects.all()),
        list(Certificate.objects.all()),
    )
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="CV-Silue-Foungnigue-Yaya.pdf"'
    return response
