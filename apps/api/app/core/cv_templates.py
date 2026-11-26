"""Versioned presentation definitions shared by the CV API and renderer."""

from app.core.repository_catalog import CATEGORIES

CV_TYPES = {
    "general": "General CV",
    "ats-friendly": "ATS-Friendly Resume",
    "professional": "Professional Resume",
    "academic": "Academic CV",
    "internship": "Internship CV",
    "entry-level": "Entry-Level CV",
    "creative": "Creative Resume",
    "technical": "Technical Resume",
    "research": "Research CV",
    "custom": "Custom CV",
}
LANGUAGES = {"id": "Indonesian", "en": "English"}
SECTION_TYPES = ["personal", "summary", "repository", "custom", "manual"]
SOURCE_CATEGORIES = {
    category.path: category for category in CATEGORIES if category.path != "custom-sections"
}
TITLES_ID = {
    "education": "Pendidikan",
    "work-experiences": "Pengalaman Kerja",
    "internships": "Magang",
    "projects": "Proyek",
    "organizations": "Organisasi",
    "committees": "Kepanitiaan",
    "certifications": "Sertifikasi",
    "achievements": "Pencapaian",
    "publications": "Publikasi",
    "volunteering": "Kegiatan Sukarela",
    "courses": "Kursus",
    "skills": "Keahlian",
    "languages": "Bahasa",
    "custom-entries": "Entri Kustom",
}
SECTION_PRESETS = {
    "personal": {
        "type": "personal",
        "titles": {"en": "Personal Information", "id": "Informasi Pribadi"},
    },
    "summary": {
        "type": "summary",
        "titles": {"en": "Professional Summary", "id": "Ringkasan Profesional"},
    },
    **{
        key: {"type": "repository", "titles": {"en": category.label, "id": TITLES_ID[key]}}
        for key, category in SOURCE_CATEGORIES.items()
    },
    "custom": {"type": "custom", "titles": {"en": "Custom Section", "id": "Bagian Kustom"}},
    "manual": {
        "type": "manual",
        "titles": {"en": "Additional Information", "id": "Informasi Tambahan"},
    },
}


def template(
    key,
    name,
    description,
    style,
    heading,
    body,
    colors,
    gap,
    padding,
    section_layout,
    header="left",
    columns=1,
):
    return {
        "key": key,
        "version": 1,
        "name": name,
        "description": description,
        "visual_style": style,
        "layout": {
            "columns": columns,
            "header_align": header,
            "page_width_mm": 210,
            "page_height_mm": 297,
        },
        "typography": {
            "heading_font": heading,
            "body_font": body,
            "body_size": 13,
            "line_height": 1.5,
        },
        "spacing": {"section_gap": gap, "item_gap": 9, "page_padding": padding},
        "print": {
            "margins_mm": dict.fromkeys(
                ("top", "right", "bottom", "left"), round(padding / 3.2) + 3
            ),
            "supports_header": section_layout != "plain",
            "supports_page_numbers": True,
        },
        "palette": dict(zip(("ink", "muted", "accent", "rule", "paper"), colors, strict=True)),
        "section_layout": section_layout,
        "supported_section_types": SECTION_TYPES,
        "preview": {"header_align": header, "columns": columns, "section_layout": section_layout},
    }


TEMPLATES = {
    (item["key"], item["version"]): item
    for item in (
        template(
            "modern-professional",
            "Modern Professional",
            "Clear headings and a teal accent.",
            "Contemporary",
            "Arial",
            "Arial",
            ("#13262b", "#465d63", "#087768", "#a6cbc2", "#ffffff"),
            22,
            38,
            "rule",
        ),
        template(
            "minimalist-ats",
            "Minimalist ATS",
            "Conventional single-column text with clear headings.",
            "Minimal",
            "Arial",
            "Arial",
            ("#171717", "#454545", "#222222", "#d4d4d4", "#ffffff"),
            16,
            36,
            "plain",
        ),
        template(
            "classic-professional",
            "Classic Professional",
            "Centered identity and serif headings.",
            "Traditional",
            "Georgia",
            "Georgia",
            ("#26272c", "#555762", "#304f70", "#a6afbc", "#ffffff"),
            20,
            42,
            "double",
            "center",
        ),
        template(
            "academic",
            "Academic",
            "Spacious, numbered headings and serif typography.",
            "Academic",
            "Georgia",
            "Georgia",
            ("#272225", "#5d5059", "#703b52", "#c8b2bd", "#fffdfb"),
            25,
            44,
            "numbered",
        ),
        template(
            "creative-modern",
            "Creative Modern",
            "Violet accent and a two-column section layout.",
            "Editorial",
            "Arial",
            "Arial",
            ("#282039", "#5c5070", "#6942a1", "#d3c4e7", "#fdfbff"),
            19,
            34,
            "block",
            "left",
            2,
        ),
    )
}
