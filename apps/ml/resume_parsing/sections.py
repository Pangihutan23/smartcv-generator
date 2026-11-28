"""Bilingual section detection with original block and line coordinates."""

import re
import unicodedata
from dataclasses import dataclass

from .schemas import Block, Document, Evidence, Method

HEADINGS = {
    "personal": (
        "personal information",
        "contact",
        "contact information",
        "data diri",
        "informasi pribadi",
        "kontak",
        "profil pribadi",
        "biodata",
    ),
    "summary": (
        "summary",
        "professional summary",
        "profile",
        "professional profile",
        "career objective",
        "objective",
        "about me",
        "tentang saya",
        "ringkasan",
        "profil",
        "ringkasan profesional",
        "tujuan karier",
    ),
    "education": ("education", "academic background", "pendidikan", "riwayat pendidikan"),
    "work-experiences": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "pengalaman",
        "pengalaman kerja",
        "riwayat kerja",
    ),
    "internships": ("internship", "internships", "magang", "pengalaman magang", "praktik kerja"),
    "organizations": (
        "organizations",
        "organisation",
        "organization experience",
        "organizational experience",
        "leadership experience",
        "organisasi",
        "pengalaman organisasi",
        "kepemimpinan",
    ),
    "committees": (
        "committee",
        "committees",
        "committee experience",
        "kepanitiaan",
        "pengalaman kepanitiaan",
        "panitia",
    ),
    "volunteering": (
        "volunteering",
        "volunteer experience",
        "volunteer work",
        "relawan",
        "pengalaman relawan",
        "kegiatan sukarela",
    ),
    "projects": (
        "projects",
        "project experience",
        "personal projects",
        "selected projects",
        "proyek",
        "pengalaman proyek",
        "proyek pribadi",
    ),
    "skills": (
        "skills",
        "key skills",
        "core competencies",
        "keahlian",
        "keterampilan",
        "kompetensi",
        "kemampuan",
    ),
    "technical": ("technical skills", "technologies", "keahlian teknis", "keterampilan teknis"),
    "soft": (
        "soft skills",
        "interpersonal skills",
        "keahlian nonteknis",
        "kemampuan interpersonal",
    ),
    "languages": ("languages", "language skills", "bahasa", "kemampuan bahasa"),
    "certifications": (
        "certificates",
        "certification",
        "certifications",
        "licenses",
        "sertifikasi",
        "sertifikat",
        "lisensi",
    ),
    "achievements": ("achievements", "awards", "honors", "prestasi", "penghargaan"),
    "courses": ("courses", "training", "professional development", "kursus", "pelatihan"),
    "publications": ("publications", "research publications", "publikasi", "karya ilmiah"),
}
INDEX = {heading: key for key, names in HEADINGS.items() for heading in names}
BULLET = re.compile(r"^(?:[•●▪◦‣*–-]\s*|\d{1,3}[.)]\s+)")


def normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def normalize_display(value: str) -> str:
    text = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    text = "".join(
        char for char in text if char in "\n\t" or unicodedata.category(char) != "Cc"
    )
    return "\n".join(" ".join(line.split()) for line in text.split("\n")).strip()


@dataclass(frozen=True)
class Line:
    block: Block
    start: int
    end: int
    section: str
    heading: str
    separated: bool = False

    @property
    def raw(self) -> str:
        return self.block.text[self.start : self.end]

    @property
    def text(self) -> str:
        return BULLET.sub("", self.raw).strip()

    @property
    def bullet(self) -> bool:
        return self.block.kind == "list" or BULLET.match(self.raw) is not None

    def evidence(self, method: Method, value: str | None = None) -> Evidence:
        start = self.raw.find(value) if value else 0
        if start < 0:
            raise ValueError("Evidence must match its source line.")
        quote = self.raw[start : start + (len(value) if value else 2000)]
        return Evidence(
            section=self.heading,
            quote=quote,
            block=self.block.id,
            page=self.block.page,
            paragraph=self.block.paragraph,
            bounds=self.block.bounds,
            start=self.start + start,
            end=self.start + start + len(quote),
            method=method,
        )


def heading_for(text: str, styled: bool) -> tuple[str, str, int] | None:
    label, colon, rest = text.partition(":")
    if key := INDEX.get(normalized(label)):
        return key, label, len(label) + 1 + len(rest) - len(rest.lstrip()) if colon else len(text)
    if styled and len(text) <= 100:
        return "unclassified", text, len(text)
    return None


def detect_sections(document: Document) -> tuple[list[Line], list[str], str]:
    section, heading, separated = "header", "Header", True
    lines, detected, language = [], [], set()
    for block in document.blocks:
        cursor = 0
        for raw in block.text.splitlines(keepends=True):
            text = raw.strip()
            start = cursor + len(raw) - len(raw.lstrip())
            cursor += len(raw)
            if not text:
                separated = True
                continue
            label, colon, _ = text.partition(":")
            project_field = (
                section == "projects"
                and colon
                and normalized(label)
                in {
                    "technologies",
                    "teknologi",
                    "tools",
                    "stack",
                }
            )
            found = None if project_field else heading_for(text, block.kind == "heading")
            if found:
                section, heading, offset = found
                if heading not in detected:
                    detected.append(heading)
                locale = language_of(heading)
                if locale:
                    language.add(locale)
                start += offset
                text = text[offset:]
                separated = True
            if text:
                lines.append(Line(block, start, start + len(text), section, heading, separated))
                separated = False
    if not language:
        context = normalized(" ".join(line.text for line in lines[:25]))
        if re.search(r"\b(pengalaman|menggunakan|sebagai|di bidang|pendidikan)\b", context):
            language.add("id")
        if re.search(r"\b(experience|developed|working|university|using)\b", context):
            language.add("en")
    return lines, detected, "mixed" if len(language) > 1 else next(iter(language), "undetermined")


def language_of(heading: str) -> str | None:
    value = normalized(heading)
    if value in {"profil", "profil pribadi", "biodata", "kontak", "informasi pribadi"}:
        return "id"
    if re.search(
        r"\b(tentang|saya|ringkasan|tujuan|pendidikan|pengalaman|magang|praktik|organisasi|"
        r"kepemimpinan|kepanitiaan|panitia|relawan|sukarela|proyek|keahlian|keterampilan|"
        r"kompetensi|kemampuan|bahasa|sertifikasi|sertifikat|lisensi|prestasi|penghargaan|"
        r"kursus|pelatihan|publikasi|ilmiah|diri)\b",
        value,
    ):
        return "id"
    return None if value in {"soft skills"} or value not in INDEX else "en"
