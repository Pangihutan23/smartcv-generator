"""Project the saved CV snapshots into the public rendering document."""

import json
import re
from datetime import date
from urllib.parse import quote, unquote, urlsplit

from app.rendering.render_schemas import (
    CVRenderDocument,
    RenderField,
    RenderItem,
    RenderSection,
    RenderValue,
)

PERSONAL_LABELS = {
    "email": ("Email", "Email"),
    "phone": ("Phone", "Telepon"),
    "location": ("Location", "Lokasi"),
    "linkedin_url": ("LinkedIn", "LinkedIn"),
    "github_url": ("GitHub", "GitHub"),
    "portfolio_url": ("Portfolio", "Portofolio"),
    "website": ("Website", "Situs web"),
}
FIELD_LABELS_ID = {
    "start_date": "Mulai",
    "end_date": "Selesai",
    "issue_date": "Diterbitkan",
    "expiration_date": "Kedaluwarsa",
    "date": "Tanggal",
    "publication_date": "Tanggal terbit",
    "completion_date": "Selesai",
    "location": "Lokasi",
    "responsibilities": "Tanggung jawab",
    "achievements": "Pencapaian",
    "skills": "Keahlian",
    "role": "Peran",
    "authors": "Penulis",
    "proficiency": "Kemahiran",
    "activities": "Kegiatan",
    "employment_type": "Jenis pekerjaan",
    "field_of_study": "Bidang studi",
    "category": "Kategori",
    "certification": "Sertifikasi",
    "is_currently_working": "Masih bekerja",
    "is_currently_studying": "Masih belajar",
    "is_active": "Aktif",
    "is_ongoing": "Sedang berlangsung",
    "project_type": "Jenis proyek",
    "technologies_used": "Teknologi",
    "years_of_experience": "Tahun pengalaman",
    "relevant_coursework": "Mata kuliah terkait",
    "project_url": "Tautan proyek",
    "repository_url": "Tautan repositori",
    "demo_url": "Tautan demo",
    "credential_url": "Tautan kredensial",
    "certificate_url": "Tautan sertifikat",
    "supporting_url": "Tautan pendukung",
    "company_website": "Situs perusahaan",
    "organization": "Organisasi",
    "problem_statement": "Rumusan masalah",
    "solution": "Solusi",
    "division": "Divisi",
    "provider": "Penyedia",
    "duration": "Durasi",
    "publishing_date": "Tanggal terbit",
    "publication_type": "Jenis publikasi",
    "publisher": "Penerbit",
    "additional_fields": "Informasi tambahan",
    "related_evidence": "Bukti terkait",
    "event_description": "Deskripsi acara",
    "committee_position": "Posisi kepanitiaan",
    "credential_id": "ID kredensial",
    "achievement_type": "Jenis pencapaian",
    "issuing_organization": "Organisasi penerbit",
    "organization_type": "Jenis organisasi",
    "projects": "Proyek",
    "position": "Posisi",
    "gpa": "IPK",
    "gpa_scale": "Skala IPK",
}
CHOICES_ID = {
    "beginner": "Pemula",
    "intermediate": "Menengah",
    "advanced": "Mahir",
    "expert": "Ahli",
    "native": "Penutur asli",
    "fluent": "Fasih",
    "professional": "Profesional",
    "basic": "Dasar",
    "technical": "Teknis",
    "soft": "Nonteknis",
    "individual": "Individu",
    "team": "Tim",
    "academic": "Akademik",
    "personal": "Pribadi",
    "research": "Riset",
    "open_source": "Sumber terbuka",
}
MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "id": "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split(),
}
EMAIL = re.compile(r"[^\s<>:@/?#]+@[^\s<>:@/?#]+\.[^\s<>:@/?#]+\Z")
UNSAFE_URL = re.compile(r"[\x00-\x20\x7f\\]")


def email_link(value: str) -> str | None:
    if EMAIL.fullmatch(value) and not UNSAFE_URL.search(value):
        return "mailto:" + quote(value, safe="@+._-")
    return None


def safe_link(value: str) -> str | None:
    if UNSAFE_URL.search(value) or re.search(r"[\x00-\x1f\x7f]", unquote(value)):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme.lower() == "mailto" and not (parts.netloc or parts.query or parts.fragment):
            return email_link(unquote(parts.path))
        if parts.scheme.lower() in {"https", "http"} and parts.hostname:
            if parts.username is None and parts.password is None:
                return parts.geturl()
    except ValueError:
        return None
    return None


def localized(value, kind: str, language: str) -> str:
    if kind == "date" and isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return value
        return f"{parsed.day} {MONTHS[language][parsed.month - 1]} {parsed.year}"
    if isinstance(value, bool):
        return ("Ya" if value else "Tidak") if language == "id" else ("Yes" if value else "No")
    if isinstance(value, (int, float)) and language == "id":
        return str(value).replace(".", ",")
    if kind == "choice" and isinstance(value, str):
        display = value.replace("_", " ")
        return CHOICES_ID.get(value, display) if language == "id" else display
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value) if value is not None else ""


def render_field(field: dict, language: str) -> RenderField:
    raw = field["value"]
    entries = raw if isinstance(raw, list) else [raw]
    kind = field["kind"]
    label = field["label"]
    if language == "id":
        label = FIELD_LABELS_ID.get(field["key"], label)
    values = tuple(
        RenderValue(
            localized(entry, kind, language),
            safe_link(entry) if kind == "url" and isinstance(entry, str) else None,
        )
        for entry in entries
    )
    return RenderField(label, values, isinstance(raw, list), field["key"])


def render_item(row: dict, language: str) -> RenderItem:
    snapshot = row["content_snapshot"]
    override = row["display_override"]
    effective = snapshot | override
    hidden = set(override.get("hidden_fields", ()))
    levels = {
        "basic": 25,
        "beginner": 25,
        "intermediate": 50,
        "professional": 75,
        "advanced": 75,
        "fluent": 90,
        "expert": 100,
        "native": 100,
    }
    source_fields = snapshot.get("fields", ())
    level = next(
        (
            levels.get(str(field["value"]))
            for field in source_fields
            if field["key"] == "proficiency" and field["key"] not in hidden
        ),
        None,
    )
    fields = tuple(
        render_field(field, language) for field in source_fields if field["key"] not in hidden
    )
    return RenderItem(
        effective.get("title", ""),
        effective.get("subtitle", ""),
        effective.get("text", ""),
        fields,
        row["display_order"],
        level,
    )


def build_document(cv: dict) -> CVRenderDocument:
    language = cv["language"]
    details = cv["personal_details_snapshot"]
    visible = []
    personal_visible = False
    full_name = professional_title = ""
    for section in sorted(cv["sections"], key=lambda row: row["display_order"]):
        if not section["is_visible"]:
            continue
        personal = ()
        if section["section_type"] == "personal":
            personal_visible = True
            full_name = details.get("full_name", "")
            professional_title = details.get("professional_title", "")
            personal = tuple(
                RenderField(
                    labels[int(language == "id")],
                    (
                        RenderValue(
                            details[key],
                            email_link(details[key])
                            if key == "email"
                            else safe_link(details[key])
                            if key not in {"phone", "location"}
                            else None,
                        ),
                    ),
                )
                for key, labels in PERSONAL_LABELS.items()
                if details.get(key)
            )
        rows = sorted(section["items"], key=lambda row: row["display_order"])
        rendered_items = (render_item(row, language) for row in rows)
        items = tuple(
            item
            for item in rendered_items
            if item.title or item.subtitle or item.text or item.fields
        )
        personal_identity = section["section_type"] == "personal" and (
            full_name or professional_title
        )
        if items or personal or personal_identity:
            visible.append(
                RenderSection(
                    section["title"],
                    section["section_type"],
                    section["display_order"],
                    items,
                    personal,
                    section.get("settings", {}).get("category", ""),
                    section.get("settings", {}).get("placement", ""),
                )
            )
    return CVRenderDocument(
        cv["id"],
        cv["revision"],
        cv["title"],
        language,
        cv["cv_type"],
        cv["template_key"],
        cv["template_version"],
        tuple(visible),
        full_name,
        professional_title,
        cv.get("design_settings", {}),
        personal_visible,
    )
