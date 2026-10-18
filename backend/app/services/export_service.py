import io
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from docx import Document
from docx.shared import Pt, Inches
from docx.oxml import parse_xml
from app.schemas.payloads import StructuredResumeDocument

def add_docx_hyperlink(paragraph, url: str, text: str, color_hex: str = "1E40AF", underline: bool = True):
    """Inserts a real clickable hyperlink into a python-docx paragraph."""
    if not url or not text:
        return
    clean_url = url.strip()
    part = paragraph.part
    r_id = part.relate_to(clean_url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = parse_xml(f'<w:hyperlink xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" r:id="{r_id}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>')
    new_run = parse_xml('<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
    rPr = parse_xml('<w:rPr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
    if color_hex:
        c = parse_xml(f'<w:color xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:val="{color_hex}"/>')
        rPr.append(c)
    if underline:
        u = parse_xml('<w:u xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:val="single"/>')
        rPr.append(u)
    new_run.append(rPr)
    t = parse_xml('<w:t xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)

class ExportService:
    """
    Pure data-driven PDF & DOCX generator.
    IMPORTANT: Operates strictly on saved StructuredResumeDocument JSON. Zero LLM calls.
    """
    @staticmethod
    def render_pdf(doc: StructuredResumeDocument, template_key: str = "technical", config: dict = None) -> bytes:
        config = config or {}
        buffer = io.BytesIO()
        page_size = LETTER if config.get("page_size") == "LETTER" else A4
        margin = float(config.get("margin_pt", 36))

        pdf = SimpleDocTemplate(
            buffer,
            pagesize=page_size,
            leftMargin=margin,
            rightMargin=margin,
            topMargin=margin,
            bottomMargin=margin
        )

        styles = getSampleStyleSheet()
        accent_hex = config.get("accent_color", "#1e3a8a" if template_key != "minimal_ats" else "#000000")
        accent_color = colors.HexColor(accent_hex)
        link_color = accent_hex if template_key != "minimal_ats" else "#0000ee"

        title_style = ParagraphStyle(
            "NameHeader",
            parent=styles["Heading1"],
            fontSize=18 if template_key != "compact" else 15,
            leading=22,
            textColor=accent_color,
            spaceAfter=2
        )
        contact_style = ParagraphStyle(
            "ContactLine",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#374151"),
            spaceAfter=8
        )
        section_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            fontSize=11,
            leading=14,
            textColor=accent_color,
            spaceBefore=8,
            spaceAfter=4
        )
        body_style = ParagraphStyle(
            "BodyCompact",
            parent=styles["Normal"],
            fontSize=9.5 if template_key != "compact" else 8.5,
            leading=13 if template_key != "compact" else 11,
            spaceAfter=3
        )

        story = []
        h = doc.header
        story.append(Paragraph(h.full_name, title_style))
        if h.headline:
            story.append(Paragraph(f"<b>{h.headline}</b>", body_style))

        contact_parts = []
        if h.email:
            email_clean = h.email.replace("mailto:", "").strip()
            contact_parts.append(f'<a href="mailto:{email_clean}"><font color="{link_color}"><u>{email_clean}</u></font></a>')
        if h.phone:
            contact_parts.append(h.phone)
        if h.location:
            contact_parts.append(h.location)
        if h.portfolio_url:
            p_url = h.portfolio_url if h.portfolio_url.startswith("http") else f"https://{h.portfolio_url}"
            contact_parts.append(f'<a href="{p_url}"><font color="{link_color}"><u>Portfolio</u></font></a>')
        if h.linkedin_url:
            l_url = h.linkedin_url if h.linkedin_url.startswith("http") else f"https://{h.linkedin_url}"
            contact_parts.append(f'<a href="{l_url}"><font color="{link_color}"><u>LinkedIn</u></font></a>')
        if h.github_url:
            g_url = h.github_url if h.github_url.startswith("http") else f"https://{h.github_url}"
            contact_parts.append(f'<a href="{g_url}"><font color="{link_color}"><u>GitHub</u></font></a>')

        story.append(Paragraph(" | ".join(contact_parts), contact_style))
        story.append(HRFlowable(width="100%", thickness=1, color=accent_color, spaceAfter=6))

        def add_section_header(title: str):
            story.append(Paragraph(title.upper(), section_style))
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#d1d5db"), spaceAfter=4))

        for sec in doc.section_order:
            if sec == "summary" and doc.summary:
                add_section_header("Professional Summary")
                story.append(Paragraph(doc.summary, body_style))

            elif sec == "skills" and doc.skills:
                add_section_header("Technical Skills")
                for cat, items in doc.skills.items():
                    if items:
                        story.append(Paragraph(f"<b>{cat}:</b> {', '.join(items)}", body_style))

            elif sec == "experience" and doc.experience:
                add_section_header("Professional Experience")
                for exp in doc.experience:
                    story.append(Paragraph(
                        f"<b>{exp.job_title}</b> — {exp.company} ({exp.start_date} – {exp.end_date})",
                        body_style
                    ))
                    for b in exp.bullets:
                        story.append(Paragraph(f"• {b}", body_style))
                    story.append(Spacer(1, 4))

            elif sec == "projects" and doc.projects:
                add_section_header("Key Projects")
                for proj in doc.projects:
                    link_items = []
                    if proj.repository_url:
                        r_url = proj.repository_url if proj.repository_url.startswith("http") else f"https://{proj.repository_url}"
                        link_items.append(f'<a href="{r_url}"><font color="{link_color}"><u>[GitHub]</u></font></a>')
                    if proj.project_url:
                        p_url = proj.project_url if proj.project_url.startswith("http") else f"https://{proj.project_url}"
                        link_items.append(f'<a href="{p_url}"><font color="{link_color}"><u>[Live Project]</u></font></a>')

                    links_str = f" | {' '.join(link_items)}" if link_items else ""
                    tech_str = f" | <i>{', '.join(proj.technologies)}</i>" if proj.technologies else ""
                    story.append(Paragraph(f"<b>{proj.name}</b>{links_str}{tech_str}", body_style))
                    if proj.description and proj.description.lower() != proj.name.lower():
                        story.append(Paragraph(proj.description, body_style))
                    for b in proj.bullets:
                        story.append(Paragraph(f"• {b}", body_style))
                    story.append(Spacer(1, 4))

            elif sec == "education" and doc.education:
                add_section_header("Education")
                for edu in doc.education:
                    grade_str = f" | Grade: {edu.grade}" if edu.grade else ""
                    story.append(Paragraph(
                        f"<b>{edu.degree} {edu.specialization}</b> — {edu.institution} ({edu.start_date} – {edu.end_date}){grade_str}",
                        body_style
                    ))

            elif sec == "certifications" and doc.certifications:
                add_section_header("Certifications")
                for cert in doc.certifications:
                    story.append(Paragraph(f"• <b>{cert.name}</b> — {cert.issuer} ({cert.date})", body_style))

            elif sec == "achievements" and doc.achievements:
                add_section_header("Achievements")
                for ach in doc.achievements:
                    story.append(Paragraph(f"• {ach}", body_style))

        pdf.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

    @staticmethod
    def render_docx(doc: StructuredResumeDocument) -> bytes:
        word_doc = Document()
        for section in word_doc.sections:
            section.top_margin = Inches(0.5)
            section.bottom_margin = Inches(0.5)
            section.left_margin = Inches(0.5)
            section.right_margin = Inches(0.5)

        h = doc.header
        title = word_doc.add_heading(h.full_name, level=0)
        title.runs[0].font.size = Pt(18)

        p_contact = word_doc.add_paragraph()
        first_item = True
        def add_separator():
            nonlocal first_item
            if not first_item:
                p_contact.add_run(" | ")
            first_item = False

        if h.email:
            add_separator()
            email_clean = h.email.replace("mailto:", "").strip()
            add_docx_hyperlink(p_contact, f"mailto:{email_clean}", email_clean)
        if h.phone:
            add_separator()
            p_contact.add_run(h.phone)
        if h.location:
            add_separator()
            p_contact.add_run(h.location)
        if h.portfolio_url:
            add_separator()
            p_url = h.portfolio_url if h.portfolio_url.startswith("http") else f"https://{h.portfolio_url}"
            add_docx_hyperlink(p_contact, p_url, "Portfolio")
        if h.linkedin_url:
            add_separator()
            l_url = h.linkedin_url if h.linkedin_url.startswith("http") else f"https://{h.linkedin_url}"
            add_docx_hyperlink(p_contact, l_url, "LinkedIn")
        if h.github_url:
            add_separator()
            g_url = h.github_url if h.github_url.startswith("http") else f"https://{h.github_url}"
            add_docx_hyperlink(p_contact, g_url, "GitHub")

        if doc.summary:
            word_doc.add_heading("PROFESSIONAL SUMMARY", level=1)
            word_doc.add_paragraph(doc.summary)

        if doc.skills:
            word_doc.add_heading("SKILLS", level=1)
            for cat, items in doc.skills.items():
                if items:
                    p = word_doc.add_paragraph()
                    p.add_run(f"{cat}: ").bold = True
                    p.add_run(", ".join(items))

        if doc.experience:
            word_doc.add_heading("EXPERIENCE", level=1)
            for exp in doc.experience:
                p = word_doc.add_paragraph()
                p.add_run(f"{exp.job_title} - {exp.company}").bold = True
                p.add_run(f" ({exp.start_date} - {exp.end_date})")
                for b in exp.bullets:
                    word_doc.add_paragraph(b, style="List Bullet")

        if doc.projects:
            word_doc.add_heading("PROJECTS", level=1)
            for proj in doc.projects:
                p = word_doc.add_paragraph()
                p.add_run(proj.name).bold = True
                if proj.repository_url:
                    p.add_run(" | ")
                    r_url = proj.repository_url if proj.repository_url.startswith("http") else f"https://{proj.repository_url}"
                    add_docx_hyperlink(p, r_url, "[GitHub]")
                if proj.project_url:
                    p.add_run(" | ")
                    p_url = proj.project_url if proj.project_url.startswith("http") else f"https://{proj.project_url}"
                    add_docx_hyperlink(p, p_url, "[Live Project]")
                if proj.technologies:
                    p.add_run(f" ({', '.join(proj.technologies)})").italic = True
                if proj.description and proj.description.lower() != proj.name.lower():
                    word_doc.add_paragraph(proj.description)
                for b in proj.bullets:
                    word_doc.add_paragraph(b, style="List Bullet")

        if doc.education:
            word_doc.add_heading("EDUCATION", level=1)
            for edu in doc.education:
                p = word_doc.add_paragraph()
                p.add_run(f"{edu.degree} — {edu.institution}").bold = True
                grade_str = f" | {edu.grade}" if edu.grade else ""
                p.add_run(f" ({edu.start_date} - {edu.end_date}){grade_str}")

        if doc.certifications:
            word_doc.add_heading("CERTIFICATIONS", level=1)
            for cert in doc.certifications:
                p = word_doc.add_paragraph()
                p.add_run(f"• {cert.name}").bold = True
                issuer_str = f" — {cert.issuer}" if cert.issuer else ""
                date_str = f" ({cert.date})" if cert.date else ""
                p.add_run(f"{issuer_str}{date_str}")

        if doc.achievements:
            word_doc.add_heading("ACHIEVEMENTS", level=1)
            for ach in doc.achievements:
                word_doc.add_paragraph(ach, style="List Bullet")

        buffer = io.BytesIO()
        word_doc.save(buffer)
        return buffer.getvalue()
