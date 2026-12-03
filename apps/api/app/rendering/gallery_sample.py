"""Fictional content for the stock template previews and gallery thumbnails."""

from dataclasses import replace
from functools import lru_cache
from uuid import UUID

from app.rendering.html_renderer import render_html
from app.rendering.render_schemas import (
    CVRenderDocument,
    ExportSettings,
    PageSize,
    RenderField,
    RenderItem,
    RenderSection,
    RenderValue,
)


def sample_document(key: str, version: int) -> CVRenderDocument:
    def item(title, subtitle="", description="", *, level=None, fields=()):
        return RenderItem(title, subtitle, description, fields, 0, level)

    def section(title, category, *entries):
        return RenderSection(title, "repository", 0, entries, category=category)

    personal = RenderSection(
        "Contact",
        "personal",
        0,
        (),
        (
            RenderField("Location", (RenderValue("Bandung, Indonesia"),)),
            RenderField("Email", (RenderValue("nara@example.org", "mailto:nara@example.org"),)),
            RenderField("Portfolio", (RenderValue("example.org", "https://example.org"),)),
        ),
    )
    summary = RenderSection(
        "Profile",
        "summary",
        1,
        (
            item(
                "",
                description="I turn complex services into clear, inclusive experiences. "
                "My work combines field research, visual systems and practical collaboration.",
            ),
        ),
    )
    timeline = key in {"premium-yellow-timeline", "professional-blue-header"}
    current = (RenderField("From", (RenderValue("2022"),), key="start_date"),) if timeline else ()
    previous = (
        (
            RenderField("From", (RenderValue("2019"),), key="start_date"),
            RenderField("To", (RenderValue("2022"),), key="end_date"),
        )
        if timeline
        else ()
    )
    experience = section(
        "Experience",
        "work-experiences",
        item(
            "Product Designer",
            "Northline Studio" if timeline else "Northline Studio  |  2022–Present",
            "Designed service workflows and responsive product interfaces. "
            "Worked with engineers to test prototypes and improve navigation.",
            fields=current,
        ),
        item(
            "Visual Designer",
            "Fieldnote Collective" if timeline else "Fieldnote Collective  |  2019–2022",
            "Developed a visual identity and accessible editorial templates for a local programme.",
            fields=previous,
        ),
    )
    education = section(
        "Education",
        "education",
        item(
            "Visual Communication",
            "Institut Contoh  |  2015–2019",
            "Focus on editorial systems, typography and information design.",
        ),
        item(
            "Inclusive Design",
            "Open Learning Studio  |  2023",
            "Coursework in usability and accessible interfaces.",
        ),
    )
    skills = section(
        "Skills",
        "skills",
        item("Product design", level=75),
        item("Prototyping", level=90),
        item("User research", level=75),
        item("Design systems", level=50),
    )
    secondary = section(
        "Languages",
        "languages",
        item("Indonesian", "Native", level=100),
        item("English", "Professional", level=75),
    )
    if key == "premium-yellow-timeline":
        secondary = RenderSection(
            "References",
            "custom",
            0,
            (item("Studio references", "Available on request"),),
        )
    elif key in {"minimalist-two-column", "corporate-navy-header"}:
        secondary = RenderSection(
            "Interests",
            "custom",
            0,
            (item("Editorial design", "Photography · Urban sketching"),),
        )
    history = (experience, education, skills, secondary)
    if key != "warm-timeline-cards":
        project = section(
            "Selected project",
            "projects",
            item(
                "Neighbourhood services guide",
                "Community project",
                "Mapped frequent questions with volunteers and organised the information around "
                "the steps residents take. Published a lightweight guide and a printable version.",
            ),
        )
        history = (
            (
                experience,
                secondary,
                education,
                project,
                skills,
            )
            if key == "premium-yellow-timeline"
            else (
                experience,
                project,
                education,
                skills,
                secondary,
            )
        )
    sections = (personal, summary, *history)
    if key == "warm-timeline-cards":
        profile = replace(personal, title="Personal profile", items=summary.items)
        sections = (profile, education, experience, skills)
    return CVRenderDocument(
        UUID(int=0),
        1,
        "SmartCV template sample",
        "en",
        "professional",
        key,
        version,
        sections,
        "Nara Santoso",
        "Product & Visual Designer",
        personal_visible=True,
    )


@lru_cache(maxsize=32)
def sample_html(key: str, version: int, paper: PageSize = "A4") -> str:
    return render_html(sample_document(key, version), ExportSettings(page_size=paper)).html
