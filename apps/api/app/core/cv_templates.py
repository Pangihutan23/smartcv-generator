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


def gallery_template(
    key,
    name,
    description,
    category,
    colors,
    *,
    regions,
    primary,
    placements,
    shape="circle",
    columns=2,
    body_size=13,
    heading_font="Arial",
    meters=False,
    tinted=False,
):
    paper, header, sidebar, accent, ink, muted, heading, rule = colors
    result = template(
        key,
        name,
        description,
        category,
        heading_font,
        "Arial",
        (ink, muted, accent, rule, paper),
        24,
        29,
        "gallery",
        columns=columns,
    )
    result["typography"]["body_size"] = body_size
    result["typography"]["line_height"] = 1.42
    result["print"]["margins_mm"] = dict.fromkeys(("top", "right", "bottom", "left"), 12)
    result["design"] = {
        "regions": regions,
        "primary": primary,
        "placements": placements,
        "portrait_shape": shape,
        "meters": meters,
        "uses_sidebar_color": "sidebar" in regions or tinted,
        "tinted_column": tinted,
        "colors": {
            "paper": paper,
            "header": header,
            "sidebar": sidebar,
            "accent": accent,
            "ink": ink,
            "muted": muted,
            "heading": heading,
            "rule": rule,
        },
    }
    return result


for definition in (
    gallery_template(
        "classic-dark-sidebar",
        "Classic Dark Sidebar",
        "Deep teal side panel, rounded labels and a prominent portrait.",
        "Sidebar",
        ("#f8f7f2", "#f8f7f2", "#21373b", "#2a5053", "#16292d", "#465b5c", "#20393b", "#92a7a2"),
        regions=("header", "sidebar", "main", "footer"),
        primary="main",
        placements=dict.fromkeys(("personal", "education", "skills", "languages"), "sidebar"),
    ),
    gallery_template(
        "corporate-navy-header",
        "Corporate Navy Header",
        "Navy masthead with an inset portrait and a full-width introduction.",
        "Corporate",
        ("#ffffff", "#173354", "#f4f7fa", "#26557d", "#172535", "#46566a", "#244b72", "#b9c8d6"),
        regions=("header", "left", "right", "footer"),
        primary="left",
        placements={
            "personal": "header",
            "summary": "header",
            **dict.fromkeys(("skills", "education", "custom", "languages"), "right"),
        },
        tinted=True,
    ),
    gallery_template(
        "modern-teal-geometric",
        "Modern Teal Geometric",
        "Angular charcoal masthead, centered portrait and compact skill indicators.",
        "Geometric",
        ("#fbfcfb", "#23292d", "#eef5f4", "#007b77", "#1b2a2c", "#43595b", "#175752", "#a2ccc5"),
        regions=("header", "left", "right", "footer"),
        primary="left",
        placements={
            "personal": "header",
            **dict.fromkeys(("education", "skills", "languages"), "right"),
        },
        shape="rounded",
        meters=True,
        tinted=True,
    ),
    gallery_template(
        "minimalist-two-column",
        "Minimalist Two-Column",
        "White space, fine ink rules and a right-aligned circular portrait.",
        "Minimal",
        ("#ffffff", "#ffffff", "#f5f5f4", "#262626", "#181818", "#555452", "#242424", "#545454"),
        regions=("header", "left", "right", "footer"),
        primary="left",
        placements=dict.fromkeys(("education", "skills", "custom", "languages"), "right"),
    ),
    gallery_template(
        "warm-timeline-cards",
        "Warm Timeline Cards",
        "Warm masthead and outlined cards connected by a single timeline.",
        "Timeline",
        ("#fffaf4", "#8c6958", "#f1dfd0", "#9c5427", "#30241e", "#675247", "#523628", "#b48d70"),
        regions=("header", "main", "footer"),
        primary="main",
        placements={},
        columns=1,
    ),
    gallery_template(
        "charcoal-yellow-sidebar",
        "Charcoal Yellow Sidebar",
        "Graphite sidebar, golden labels and diagonal corner accents.",
        "Sidebar",
        ("#fcfcfa", "#fcfcfa", "#232a30", "#dfb94c", "#202d35", "#475661", "#263744", "#a3a9ad"),
        regions=("header", "sidebar", "main", "footer"),
        primary="main",
        placements=dict.fromkeys(("personal", "languages"), "sidebar"),
    ),
    gallery_template(
        "professional-blue-header",
        "Professional Blue Header",
        "Blue identity band with a centered portrait and separated content columns.",
        "Professional",
        ("#ffffff", "#153c76", "#edf2fa", "#285997", "#172844", "#49607a", "#1f4681", "#9bafd0"),
        regions=("header", "left", "right", "footer"),
        primary="right",
        placements={
            "personal": "header",
            "summary": "header",
            **dict.fromkeys(("skills", "education", "languages"), "left"),
        },
    ),
    gallery_template(
        "premium-yellow-timeline",
        "Premium Yellow Timeline",
        "D-shaped portrait, dark sidebar and gold markers on parallel timelines.",
        "Timeline",
        ("#ffffff", "#eeeeec", "#303032", "#f1b000", "#232322", "#505050", "#292927", "#90908c"),
        regions=("header", "sidebar", "main", "footer"),
        primary="main",
        placements=dict.fromkeys(("personal", "education", "custom"), "sidebar"),
        shape="d",
        meters=True,
    ),
):
    TEMPLATES[(definition["key"], definition["version"])] = definition


def design_colors(definition):
    if design := definition.get("design"):
        return design["colors"]
    return definition["palette"] | {"heading": definition["palette"]["accent"]}


PALETTES = {
    name: dict(
        zip(
            ("paper", "header", "sidebar", "accent", "ink", "muted", "heading", "rule"),
            colors,
            strict=True,
        )
    )
    for name, colors in {
        "Professional Navy": (
            "#f8fafc",
            "#173354",
            "#203e5c",
            "#285c91",
            "#172735",
            "#46576a",
            "#254d74",
            "#aebdcb",
        ),
        "Charcoal and Gold": (
            "#fdfcf9",
            "#ece9e1",
            "#2d3134",
            "#dca800",
            "#242522",
            "#55544e",
            "#3e392b",
            "#aca38e",
        ),
        "Forest Green": (
            "#f8fbf5",
            "#214a36",
            "#1b3b2d",
            "#386a4b",
            "#20352a",
            "#4d6254",
            "#31583f",
            "#9cb6a3",
        ),
        "Modern Teal": (
            "#f6fcfb",
            "#214a4c",
            "#183d40",
            "#008078",
            "#193134",
            "#49666a",
            "#225956",
            "#9abeb9",
        ),
        "Warm Beige": (
            "#fffaf3",
            "#af8c75",
            "#61483e",
            "#a3633f",
            "#33251e",
            "#654f44",
            "#654531",
            "#c6a58a",
        ),
        "Monochrome": (
            "#ffffff",
            "#e7e7e7",
            "#292929",
            "#4d4d4d",
            "#191919",
            "#515151",
            "#292929",
            "#aaaaaa",
        ),
        "Royal Blue": (
            "#f8fbff",
            "#204491",
            "#17356d",
            "#345eb6",
            "#182949",
            "#4b6082",
            "#284c95",
            "#a2b4d7",
        ),
        "Burgundy": (
            "#fdf8f8",
            "#6d3047",
            "#492237",
            "#9b4165",
            "#392431",
            "#654c59",
            "#70354d",
            "#bc9bad",
        ),
        "Emerald": (
            "#f4fcf7",
            "#126451",
            "#114a40",
            "#1c8469",
            "#17382e",
            "#466457",
            "#1c6350",
            "#9cbdac",
        ),
    }.items()
}
