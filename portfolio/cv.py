"""CV PDF généré depuis les données du portfolio (toujours à jour).

Design inspiré des codes des CV professionnels modernes (en-tête
éditorial avec photo en arche, bandeau contact à icônes, colonne
compétences à barres, projets en timeline, certificats en cartes),
dans l'identité du portfolio : crème / vert profond / or, Fraunces +
Public Sans embarquées (licence OFL, voir fonts/OFL.txt).

Aucun fait inventé : uniquement profil, compétences, projets et
certificats présents en base. L'e-mail n'apparaît que s'il est déjà
renseigné (donc public) dans le profil.
"""

import io
from pathlib import Path

from django.http import HttpResponse
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .models import Certificate, Profile, Project, Skill

CREAM = (0.973, 0.953, 0.910)
PAPER = (1.0, 0.992, 0.973)
GREEN = (0.055, 0.180, 0.118)
GREEN_2 = (0.094, 0.263, 0.176)
SAGE = (0.906, 0.925, 0.859)
SAGE_LINE = (0.780, 0.812, 0.710)
GOLD = (0.710, 0.522, 0.169)
GOLD_SOFT = (0.851, 0.725, 0.416)
INK = (0.098, 0.153, 0.114)
MUTED = (0.345, 0.396, 0.353)

PORTFOLIO_URL = "https://portfolio-nl18.onrender.com"

_FONTS_DIR = Path(__file__).resolve().parent / "fonts"
_FONT_FILES = {
    "Fraunces": "Fraunces-Bold.ttf",
    "Fraunces-Italic": "Fraunces-SemiBoldItalic.ttf",
    "PublicSans": "PublicSans-Regular.ttf",
    "PublicSans-SemiBold": "PublicSans-SemiBold.ttf",
    "PublicSans-Bold": "PublicSans-Bold.ttf",
    "PublicSans-ExtraBold": "PublicSans-ExtraBold.ttf",
    "PublicSans-Italic": "PublicSans-Italic.ttf",
}
_FONT_FALLBACKS = {
    "Fraunces": "Times-Bold",
    "Fraunces-Italic": "Times-Italic",
    "PublicSans": "Helvetica",
    "PublicSans-SemiBold": "Helvetica-Bold",
    "PublicSans-Bold": "Helvetica-Bold",
    "PublicSans-ExtraBold": "Helvetica-Bold",
    "PublicSans-Italic": "Helvetica-Oblique",
}
_fonts_ready = False


def _register_fonts():
    """Enregistre Fraunces + Public Sans ; repli propre si absentes."""
    global _fonts_ready
    if _fonts_ready:
        return
    for name, filename in _FONT_FILES.items():
        path = _FONTS_DIR / filename
        if path.exists() and name not in pdfmetrics.getRegisteredFontNames():
            try:
                pdfmetrics.registerFont(TTFont(name, str(path)))
            except Exception:
                pass
    _fonts_ready = True


def _font(name):
    _register_fonts()
    if name in pdfmetrics.getRegisteredFontNames():
        return name
    return _FONT_FALLBACKS[name]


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
        # Recadrage portrait (ratio arche ~0,81), visage dans le tiers haut.
        crop_w = min(int(width * 0.80), int(height * 0.81))
        crop_h = int(crop_w / 0.81)
        left = (width - crop_w) // 2
        top = max(0, min(int(height * 0.14), height - crop_h))
        image = image.crop((left, top, left + crop_w, top + crop_h))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=90)
        buffer.seek(0)
        return ImageReader(buffer)
    except Exception:
        return None


def _qr_reader(url=PORTFOLIO_URL):
    """QR code du portfolio, aux couleurs du CV (vert sur crème)."""
    try:
        import segno

        buffer = io.BytesIO()
        segno.make(url, error="m").save(
            buffer, kind="png", scale=10, border=2,
            dark="#0e2e1e", light="#fffdf8",
        )
        buffer.seek(0)
        return ImageReader(buffer)
    except Exception:
        return None


def _spaced(pdf, text, x, y, font, size, spacing=1.6, color=GOLD, align="left"):
    pdf.saveState()
    pdf.setFillColorRGB(*color)
    pdf.setFont(font, size)
    try:
        pdf.setCharSpace(spacing)
    except Exception:
        pass
    if align == "right":
        width = pdf.stringWidth(text, font, size) + spacing * max(len(text) - 1, 0)
        pdf.drawString(x - width, y, text)
    else:
        pdf.drawString(x, y, text)
    pdf.restoreState()


def _icon(pdf, kind, cx, cy, r=3.1 * mm):
    """Petite icône contact dessinée en vectoriel, cercle or, trait vert."""
    pdf.saveState()
    pdf.setFillColorRGB(*GOLD_SOFT)
    pdf.circle(cx, cy, r, stroke=0, fill=1)
    pdf.setStrokeColorRGB(*GREEN)
    pdf.setFillColorRGB(*GREEN)
    pdf.setLineWidth(0.75)
    s = r * 0.52
    if kind == "mail":
        pdf.roundRect(cx - s, cy - s * 0.72, 2 * s, 1.44 * s, 0.5, stroke=1, fill=0)
        path = pdf.beginPath()
        path.moveTo(cx - s, cy + s * 0.72)
        path.lineTo(cx, cy - s * 0.15)
        path.lineTo(cx + s, cy + s * 0.72)
        pdf.drawPath(path, stroke=1, fill=0)
    elif kind == "pin":
        pdf.circle(cx, cy + s * 0.35, s * 0.62, stroke=1, fill=0)
        path = pdf.beginPath()
        path.moveTo(cx - s * 0.55, cy + s * 0.05)
        path.lineTo(cx, cy - s * 1.05)
        path.lineTo(cx + s * 0.55, cy + s * 0.05)
        pdf.drawPath(path, stroke=1, fill=0)
        pdf.circle(cx, cy + s * 0.35, s * 0.22, stroke=0, fill=1)
    elif kind == "globe":
        pdf.circle(cx, cy, s * 0.95, stroke=1, fill=0)
        pdf.line(cx - s * 0.95, cy, cx + s * 0.95, cy)
        pdf.ellipse(cx - s * 0.45, cy - s * 0.95, cx + s * 0.45, cy + s * 0.95, stroke=1, fill=0)
    else:  # link
        pdf.roundRect(cx - s * 1.05, cy - s * 0.42, 1.35 * s, 0.84 * s, 0.42 * s, stroke=1, fill=0)
        pdf.roundRect(cx - s * 0.30, cy - s * 0.42, 1.35 * s, 0.84 * s, 0.42 * s, stroke=1, fill=0)
    pdf.restoreState()


def build_cv_pdf(profile, projects, skills, certificates):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setTitle("CV — " + (profile.name if profile else "Portfolio"))
    pdf.setAuthor(profile.name if profile else "")
    width, height = A4
    margin = 14 * mm
    content_w = width - 2 * margin

    serif = _font("Fraunces")
    serif_it = _font("Fraunces-Italic")
    sans = _font("PublicSans")
    sans_sb = _font("PublicSans-SemiBold")
    sans_b = _font("PublicSans-Bold")
    sans_xb = _font("PublicSans-ExtraBold")
    sans_it = _font("PublicSans-Italic")

    name = profile.name if profile else "Portfolio"
    role = profile.role if profile else ""

    def background():
        pdf.setFillColorRGB(*CREAM)
        pdf.rect(0, 0, width, height, stroke=0, fill=1)

    def footer(page_no):
        pdf.setFillColorRGB(*MUTED)
        pdf.setFont(sans_it, 7.4)
        pdf.drawString(margin, 10 * mm, "CV généré depuis le portfolio en ligne")
        pdf.setFont(sans_sb, 7.4)
        pdf.drawRightString(width - margin, 10 * mm, f"{page_no} / 2")

    def section_heading(number, title, x, y, w):
        _spaced(pdf, number, x, y, sans_xb, 9, spacing=1.2, color=GOLD)
        _spaced(pdf, title.upper(), x + 9 * mm, y, sans_xb, 10.5, spacing=2.0, color=GREEN)
        pdf.setStrokeColorRGB(*GOLD)
        pdf.setLineWidth(1.0)
        pdf.line(x, y - 2.6 * mm, x + 14 * mm, y - 2.6 * mm)
        pdf.setStrokeColorRGB(*SAGE_LINE)
        pdf.setLineWidth(0.6)
        pdf.line(x + 14 * mm, y - 2.6 * mm, x + w, y - 2.6 * mm)
        return y - 9 * mm

    # ================= PAGE 1 =================
    background()

    # --- En-tête éditorial ---
    top = height - margin
    photo_w, photo_h = 40 * mm, 49.5 * mm
    photo_x = width - margin - photo_w
    photo_y = top - photo_h
    # Halo décoratif derrière la photo
    pdf.saveState()
    pdf.setFillColorRGB(*SAGE)
    pdf.circle(photo_x + photo_w / 2, photo_y + photo_h - 6 * mm, 27 * mm, stroke=0, fill=1)
    pdf.setStrokeColorRGB(*GOLD_SOFT)
    pdf.setLineWidth(0.8)
    pdf.circle(photo_x + photo_w / 2, photo_y + photo_h - 6 * mm, 30 * mm, stroke=1, fill=0)
    pdf.restoreState()
    photo = _photo_reader(profile)
    if photo:
        pdf.saveState()
        clip = pdf.beginPath()
        # Arche : haut très arrondi, bas légèrement arrondi
        clip.roundRect(photo_x, photo_y, photo_w, photo_h, 9 * mm)
        pdf.clipPath(clip, stroke=0, fill=0)
        pdf.drawImage(photo, photo_x, photo_y, photo_w, photo_h,
                      preserveAspectRatio=True, anchor="c", mask="auto")
        pdf.restoreState()
        pdf.setStrokeColorRGB(*GOLD)
        pdf.setLineWidth(1.2)
        pdf.roundRect(photo_x, photo_y, photo_w, photo_h, 9 * mm, stroke=1, fill=0)

    head_w = photo_x - margin - 8 * mm
    y = top - 4 * mm
    _spaced(pdf, "CURRICULUM VITAE", margin, y, sans_xb, 8.5, spacing=3.2, color=GOLD)
    y -= 11 * mm
    pdf.setFillColorRGB(*GREEN)
    for line in _wrap(pdf, name, serif, 29, head_w):
        pdf.setFont(serif, 29)
        pdf.drawString(margin, y, line)
        y -= 10.5 * mm
    y += 2.5 * mm
    if role:
        for line in _wrap(pdf, role.upper(), sans_xb, 10.5, head_w):
            _spaced(pdf, line, margin, y, sans_xb, 10.5, spacing=1.1, color=GREEN_2)
            y -= 5.6 * mm
    if profile and profile.tagline:
        y -= 1.5 * mm
        pdf.setFillColorRGB(*INK)
        pdf.setFont(serif_it, 12.5)
        for line in _wrap(pdf, profile.tagline, serif_it, 12.5, head_w):
            pdf.drawString(margin, y, line)
            y -= 6.2 * mm

    # --- Bandeau contact ---
    contacts = []
    if profile and profile.email:
        contacts.append(("mail", profile.email, f"mailto:{profile.email}"))
    if profile and profile.location:
        contacts.append(("pin", profile.location, None))
    if profile and profile.github_url:
        contacts.append(("link", profile.github_url.replace("https://", "").rstrip("/"),
                         profile.github_url))
    if profile and profile.linkedin_url:
        contacts.append(("link", profile.linkedin_url.replace("https://", "").rstrip("/"),
                         profile.linkedin_url))
    contacts.append(("globe", PORTFOLIO_URL.replace("https://", ""), PORTFOLIO_URL))

    band_y = min(photo_y, y) - 13 * mm
    pdf.setFillColorRGB(*GREEN)
    pdf.roundRect(margin, band_y, content_w, 11 * mm, 3 * mm, stroke=0, fill=1)
    # Répartition des contacts sur la largeur du bandeau
    pdf.setFont(sans_sb, 8.4)
    widths = [7.5 * mm + pdf.stringWidth(text, sans_sb, 8.4) for _, text, _ in contacts]
    total = sum(widths)
    gap = 12 * mm if len(contacts) > 1 else 0
    cx = margin + max((content_w - total - gap * max(len(contacts) - 1, 0)) / 2, 5 * mm)
    cy = band_y + 5.5 * mm
    for (kind, text, url), item_w in zip(contacts, widths):
        _icon(pdf, kind, cx + 3.1 * mm, cy)
        pdf.setFillColorRGB(*CREAM)
        pdf.setFont(sans_sb, 8.4)
        pdf.drawString(cx + 7.5 * mm, cy - 1.45 * mm, text)
        if url:
            pdf.linkURL(url, (cx, band_y, cx + item_w, band_y + 11 * mm))
        cx += item_w + gap

    # --- Corps : colonne compétences + colonne principale ---
    body_top = band_y - 8 * mm
    body_bottom = 16 * mm
    left_w = 56 * mm
    # Panneau latéral
    pdf.setFillColorRGB(*SAGE)
    pdf.roundRect(margin, body_bottom, left_w, body_top - body_bottom, 4 * mm, stroke=0, fill=1)

    lx = margin + 6 * mm
    lw = left_w - 12 * mm
    ly = body_top - 8 * mm
    if skills:
        _spaced(pdf, "COMPÉTENCES", lx, ly, sans_xb, 9.5, spacing=1.8, color=GREEN)
        ly -= 3 * mm
        pdf.setStrokeColorRGB(*GOLD)
        pdf.setLineWidth(1.0)
        pdf.line(lx, ly, lx + 12 * mm, ly)
        ly -= 7.5 * mm
        for skill in skills:
            pdf.setFillColorRGB(*INK)
            pdf.setFont(sans_sb, 8.8)
            pdf.drawString(lx, ly, skill.name)
            pdf.setFillColorRGB(*GOLD)
            pdf.setFont(sans_xb, 8.8)
            pdf.drawRightString(lx + lw, ly, f"{skill.proficiency} %")
            ly -= 3.6 * mm
            pdf.setFillColorRGB(1, 1, 1)
            pdf.roundRect(lx, ly, lw, 2.0 * mm, 1.0 * mm, stroke=0, fill=1)
            pdf.setFillColorRGB(*GREEN_2)
            bar_w = max(lw * skill.proficiency / 100, 2.0 * mm)
            pdf.roundRect(lx, ly, bar_w, 2.0 * mm, 1.0 * mm, stroke=0, fill=1)
            pdf.setFillColorRGB(*GOLD)
            pdf.circle(lx + bar_w, ly + 1.0 * mm, 1.55 * mm, stroke=0, fill=1)
            ly -= 8.8 * mm

    if profile and profile.personality:
        ly -= 2 * mm
        _spaced(pdf, "ATOUTS", lx, ly, sans_xb, 9.5, spacing=1.8, color=GREEN)
        ly -= 3 * mm
        pdf.setStrokeColorRGB(*GOLD)
        pdf.line(lx, ly, lx + 12 * mm, ly)
        ly -= 8 * mm
        chips = [c.strip() for c in profile.personality.replace("·", ",").split(",") if c.strip()]
        chip_x = lx
        for chip in chips:
            pdf.setFont(sans_b, 8.2)
            chip_w = pdf.stringWidth(chip, sans_b, 8.2) + 7 * mm
            if chip_x + chip_w > lx + lw:
                chip_x = lx
                ly -= 9 * mm
            pdf.setFillColorRGB(*GREEN)
            pdf.roundRect(chip_x, ly - 2.2 * mm, chip_w, 7 * mm, 3.5 * mm, stroke=0, fill=1)
            pdf.setFillColorRGB(*CREAM)
            pdf.drawCentredString(chip_x + chip_w / 2, ly, chip)
            chip_x += chip_w + 3 * mm
        ly -= 12 * mm

    # QR ancré en bas du panneau latéral
    qr = _qr_reader()
    if qr:
        qr_size = 29 * mm
        qr_x = margin + (left_w - qr_size) / 2
        qr_y = body_bottom + 17 * mm
        pdf.setFillColorRGB(*PAPER)
        pdf.roundRect(qr_x - 3.5 * mm, qr_y - 3.5 * mm, qr_size + 7 * mm,
                      qr_size + 7 * mm, 3.5 * mm, stroke=0, fill=1)
        pdf.setStrokeColorRGB(*GOLD)
        pdf.setLineWidth(1.1)
        pdf.roundRect(qr_x - 3.5 * mm, qr_y - 3.5 * mm, qr_size + 7 * mm,
                      qr_size + 7 * mm, 3.5 * mm, stroke=1, fill=0)
        pdf.drawImage(qr, qr_x, qr_y, qr_size, qr_size, mask="auto")
        pdf.linkURL(PORTFOLIO_URL, (qr_x, qr_y, qr_x + qr_size, qr_y + qr_size))
        pdf.setFillColorRGB(*GREEN)
        pdf.setFont(sans_xb, 8.2)
        pdf.drawCentredString(margin + left_w / 2, qr_y - 8.6 * mm,
                              "Scannez pour voir mon portfolio")
        pdf.setFillColorRGB(*GOLD)
        pdf.setFont(sans_sb, 7.6)
        pdf.drawCentredString(margin + left_w / 2, qr_y - 12.6 * mm,
                              PORTFOLIO_URL.replace("https://", ""))

    # Colonne principale
    x = margin + left_w + 8 * mm
    main_w = width - margin - x
    y = body_top - 2 * mm

    if profile and profile.about:
        y = section_heading("01", "Profil", x, y, main_w)
        pdf.setFillColorRGB(*INK)
        pdf.setFont(sans, 9.8)
        for line in _wrap(pdf, profile.about, sans, 9.8, main_w):
            pdf.drawString(x, y, line)
            y -= 5.5 * mm
        y -= 6 * mm

    if projects:
        y = section_heading("02", "Projets déployés", x, y, main_w)
        timeline_x = x + 1.6 * mm
        text_x = x + 8 * mm
        text_w = main_w - 8 * mm
        dot_ys = []
        for project in projects:
            pdf.setFillColorRGB(*GOLD)
            dot_ys.append(y + 1.2 * mm)
            pdf.circle(timeline_x, y + 1.2 * mm, 1.7 * mm, stroke=0, fill=1)
            pdf.setFillColorRGB(*PAPER)
            pdf.circle(timeline_x, y + 1.2 * mm, 0.75 * mm, stroke=0, fill=1)
            pdf.setFillColorRGB(*GREEN)
            pdf.setFont(serif, 14)
            for line in _wrap(pdf, project.title, serif, 14, text_w):
                pdf.drawString(text_x, y, line)
                y -= 6.4 * mm
            if project.summary:
                pdf.setFillColorRGB(*MUTED)
                pdf.setFont(sans, 9.5)
                for line in _wrap(pdf, project.summary, sans, 9.5, text_w):
                    pdf.drawString(text_x, y, line)
                    y -= 4.9 * mm
            techs = project.technology_list if hasattr(project, "technology_list") else []
            if techs:
                y -= 1.6 * mm
                chip_x = text_x
                for tech in techs:
                    pdf.setFont(sans_b, 7.6)
                    chip_w = pdf.stringWidth(tech, sans_b, 7.6) + 5.5 * mm
                    if chip_x + chip_w > text_x + text_w:
                        chip_x = text_x
                        y -= 7.6 * mm
                    pdf.setFillColorRGB(*SAGE)
                    pdf.roundRect(chip_x, y - 1.9 * mm, chip_w, 6.2 * mm, 3.1 * mm,
                                  stroke=0, fill=1)
                    pdf.setStrokeColorRGB(*SAGE_LINE)
                    pdf.setLineWidth(0.6)
                    pdf.roundRect(chip_x, y - 1.9 * mm, chip_w, 6.2 * mm, 3.1 * mm,
                                  stroke=1, fill=0)
                    pdf.setFillColorRGB(*GREEN_2)
                    pdf.drawCentredString(chip_x + chip_w / 2, y, tech)
                    chip_x += chip_w + 2.4 * mm
                y -= 7.6 * mm
            if project.project_url:
                pdf.setFillColorRGB(*GOLD)
                pdf.setFont(sans_sb, 8.4)
                label = project.project_url.replace("https://", "").rstrip("/")
                pdf.drawString(text_x, y, label)
                pdf.linkURL(project.project_url,
                            (text_x, y - 1.5 * mm,
                             text_x + pdf.stringWidth(label, sans_sb, 8.4), y + 3.5 * mm))
                y -= 5.4 * mm
            y -= 6.5 * mm
        pdf.setStrokeColorRGB(*SAGE_LINE)
        pdf.setLineWidth(0.9)
        pdf.line(timeline_x, dot_ys[0], timeline_x, dot_ys[-1]) if len(dot_ys) > 1 else None

    footer(1)
    pdf.showPage()

    # ================= PAGE 2 : CERTIFICATS =================
    background()
    # Mini-en-tête
    pdf.setFillColorRGB(*GREEN)
    pdf.rect(0, height - 20 * mm, width, 20 * mm, stroke=0, fill=1)
    pdf.setFillColorRGB(*GOLD)
    pdf.rect(0, height - 21.2 * mm, width, 1.2 * mm, stroke=0, fill=1)
    pdf.setFillColorRGB(*CREAM)
    pdf.setFont(serif, 15)
    pdf.drawString(margin, height - 13.5 * mm, name)
    if role:
        _spaced(pdf, role.upper(), width - margin, height - 13.5 * mm,
                sans_xb, 8, spacing=1.2, color=GOLD_SOFT, align="right")

    y = height - 32 * mm
    if certificates:
        y = section_heading("03", "Certificats", margin, y, content_w)
        pdf.setFillColorRGB(*MUTED)
        pdf.setFont(sans_it, 9.4)
        pdf.drawString(margin, y,
                       f"{len(certificates)} certificats obtenus, consultables en un clic "
                       "sur le portfolio en ligne.")
        y -= 9 * mm

        categories = dict(Certificate.CATEGORY_CHOICES)
        grouped = []
        for certificate in certificates:
            if grouped and grouped[-1][0] == certificate.category:
                grouped[-1][1].append(certificate)
            else:
                grouped.append((certificate.category, [certificate]))

        col_gap = 6 * mm
        card_w = (content_w - col_gap) / 2
        for category, items in grouped:
            # En-tête de catégorie avec compteur
            _spaced(pdf, categories.get(category, category).upper(), margin, y,
                    sans_xb, 9.5, spacing=1.6, color=GREEN_2)
            count = str(len(items))
            pdf.setFont(sans_xb, 8.4)
            pill_w = pdf.stringWidth(count, sans_xb, 8.4) + 6 * mm
            label_w = pdf.stringWidth(categories.get(category, category).upper(),
                                      sans_xb, 9.5) + 1.6 * len(category)
            pdf.setFillColorRGB(*GOLD)
            pdf.roundRect(margin + label_w + 4 * mm, y - 1.8 * mm, pill_w, 6.4 * mm,
                          3.2 * mm, stroke=0, fill=1)
            pdf.setFillColorRGB(*PAPER)
            pdf.drawCentredString(margin + label_w + 4 * mm + pill_w / 2, y, count)
            y -= 6.5 * mm

            for index in range(0, len(items), 2):
                row = items[index:index + 2]
                # Hauteur de ligne selon le titre le plus long
                heights = []
                for certificate in row:
                    lines = _wrap(pdf, certificate.title, sans_sb, 9.3, card_w - 13 * mm)
                    heights.append(max(14.5 * mm, 6 * mm + len(lines) * 4.6 * mm
                                       + (4.4 * mm if certificate.issuer else 0)))
                row_h = max(heights)
                for col, certificate in enumerate(row):
                    card_x = margin + col * (card_w + col_gap)
                    card_y = y - row_h
                    pdf.setFillColorRGB(*PAPER)
                    pdf.roundRect(card_x, card_y, card_w, row_h, 3 * mm, stroke=0, fill=1)
                    pdf.setStrokeColorRGB(*SAGE_LINE)
                    pdf.setLineWidth(0.7)
                    pdf.roundRect(card_x, card_y, card_w, row_h, 3 * mm, stroke=1, fill=0)
                    pdf.setFillColorRGB(*GOLD)
                    pdf.roundRect(card_x, card_y + 3 * mm, 1.6 * mm, row_h - 6 * mm,
                                  0.8 * mm, stroke=0, fill=1)
                    # Médaille
                    medal_x, medal_y = card_x + 7.5 * mm, card_y + row_h - 7.5 * mm
                    pdf.setFillColorRGB(*SAGE)
                    pdf.circle(medal_x, medal_y, 3.6 * mm, stroke=0, fill=1)
                    pdf.setStrokeColorRGB(*GOLD)
                    pdf.setLineWidth(0.9)
                    pdf.circle(medal_x, medal_y, 3.6 * mm, stroke=1, fill=0)
                    pdf.setStrokeColorRGB(*GOLD)
                    pdf.setLineWidth(1.3)
                    check = pdf.beginPath()
                    check.moveTo(medal_x - 1.7 * mm, medal_y - 0.1 * mm)
                    check.lineTo(medal_x - 0.5 * mm, medal_y - 1.3 * mm)
                    check.lineTo(medal_x + 1.9 * mm, medal_y + 1.5 * mm)
                    pdf.drawPath(check, stroke=1, fill=0)
                    pdf.setFillColorRGB(*INK)
                    pdf.setFont(sans_sb, 9.3)
                    ty = card_y + row_h - 6.2 * mm
                    for line in _wrap(pdf, certificate.title, sans_sb, 9.3,
                                      card_w - 13 * mm):
                        pdf.drawString(card_x + 13.5 * mm, ty, line)
                        ty -= 4.6 * mm
                    if certificate.issuer:
                        pdf.setFillColorRGB(*MUTED)
                        pdf.setFont(sans, 8.4)
                        pdf.drawString(card_x + 13.5 * mm, ty, certificate.issuer)
                y -= row_h + 4 * mm
            y -= 6 * mm

    # Bandeau portfolio en pied de page 2
    banner_h = 30 * mm
    banner_y = 17 * mm
    pdf.setFillColorRGB(*GREEN)
    pdf.roundRect(margin, banner_y, content_w, banner_h, 4 * mm, stroke=0, fill=1)
    pdf.setFillColorRGB(*GOLD)
    pdf.roundRect(margin, banner_y, 1.8 * mm, banner_h, 0.9 * mm, stroke=0, fill=1)
    pdf.setFillColorRGB(*CREAM)
    pdf.setFont(serif_it, 13)
    pdf.drawString(margin + 9 * mm, banner_y + banner_h - 11 * mm,
                   "Envie d'en voir plus ?")
    pdf.setFont(sans, 9.6)
    pdf.setFillColorRGB(*GOLD_SOFT)
    pdf.drawString(margin + 9 * mm, banner_y + banner_h - 18 * mm,
                   "Projets déployés et certificats consultables sur le portfolio :")
    pdf.setFont(sans_xb, 10.5)
    pdf.setFillColorRGB(*CREAM)
    label = PORTFOLIO_URL.replace("https://", "")
    pdf.drawString(margin + 9 * mm, banner_y + 8 * mm, label)
    pdf.linkURL(PORTFOLIO_URL, (margin, banner_y, width - margin, banner_y + banner_h))
    qr2 = _qr_reader()
    if qr2:
        size = 23 * mm
        qx = width - margin - size - 6 * mm
        qy = banner_y + (banner_h - size) / 2
        pdf.setFillColorRGB(*PAPER)
        pdf.roundRect(qx - 2.5 * mm, qy - 2.5 * mm, size + 5 * mm, size + 5 * mm,
                      3 * mm, stroke=0, fill=1)
        pdf.drawImage(qr2, qx, qy, size, size, mask="auto")
        pdf.linkURL(PORTFOLIO_URL, (qx, qy, qx + size, qy + size))

    footer(2)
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
