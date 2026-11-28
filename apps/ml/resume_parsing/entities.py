"""Conservative extraction of repository-shaped records and their source quotes."""

import re
from collections.abc import Iterable
from datetime import date

from pydantic import ValidationError
from pydantic.networks import validate_email

from .schemas import Item
from .sections import Line, normalized

EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.UNICODE)
PHONE = re.compile(
    r"(?<![\w/])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.-]?\d{2,4}[\s.-]?\d{3,5}(?![\w/])"
)
URL = re.compile(r"(?i)(?:https?://|www\.|(?:linkedin|github)\.com/)[^\s|<>]+")
NAME = re.compile(r"[^\W\d_][^\W\d_.'’\-]*(?:\s+[^\W\d_][^\W\d_.'’\-]*){1,5}$")
DATE = re.compile(
    r"(?<![\w.])(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.]\d{1,2}[/.]\d{2,4}|"
    r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,10}\s+\d{4}|"
    r"(?:Jan\w*|Feb\w*|Mar\w*|Apr\w*|May|Mei|Jun\w*|Jul\w*|Aug\w*|Agu\w*|"
    r"Sep\w*|Oct\w*|Okt\w*|Nov\w*|Dec\w*|Des\w*)[ .]+\d{4}|"
    r"\d{4}[-/]\d{2}|(?:19|20)\d{2}|present|sekarang|saat ini|now)(?![\w.])",
    re.I,
)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTHS_ID = {"mei": 5, "agu": 8, "okt": 10, "des": 12}
TITLE = {
    "education": "institution_name",
    "work-experiences": "position",
    "internships": "position",
    "organizations": "organization_name",
    "committees": "event_name",
    "volunteering": "organization",
    "projects": "project_name",
    "certifications": "certification_name",
    "achievements": "title",
    "courses": "course_name",
    "publications": "title",
    "languages": "name",
}
NAMES = {
    "education": {
        "university": "institution_name",
        "universitas": "institution_name",
        "institution": "institution_name",
        "institusi": "institution_name",
        "school": "institution_name",
        "sekolah": "institution_name",
        "degree": "degree",
        "gelar": "degree",
        "major": "field_of_study",
        "field of study": "field_of_study",
        "jurusan": "field_of_study",
        "program studi": "field_of_study",
    },
    "work-experiences": {
        "company": "company_name",
        "employer": "company_name",
        "perusahaan": "company_name",
        "role": "position",
        "jenis pekerjaan": "employment_type",
        "employment type": "employment_type",
    },
    "internships": {"company": "company", "perusahaan": "company", "role": "position"},
    "organizations": {
        "organization": "organization_name",
        "organisasi": "organization_name",
        "role": "position",
        "peran": "position",
        "division": "division",
        "divisi": "division",
    },
    "committees": {
        "event": "event_name",
        "acara": "event_name",
        "organization": "organization",
        "organisasi": "organization",
        "role": "committee_position",
        "peran": "committee_position",
        "position": "committee_position",
    },
    "volunteering": {
        "organization": "organization",
        "organisasi": "organization",
        "role": "role",
        "peran": "role",
    },
    "projects": {
        "project": "project_name",
        "proyek": "project_name",
        "role": "role",
        "peran": "role",
        "organization": "organization",
        "organisasi": "organization",
        "technologies": "technologies_used",
        "teknologi": "technologies_used",
        "tools": "technologies_used",
        "stack": "technologies_used",
    },
    "certifications": {
        "certification": "certification_name",
        "sertifikasi": "certification_name",
        "issuer": "issuing_organization",
        "penerbit": "issuing_organization",
        "credential id": "credential_id",
    },
    "achievements": {"award": "title", "penghargaan": "title", "issuer": "issuing_organization"},
    "courses": {
        "course": "course_name",
        "kursus": "course_name",
        "provider": "provider",
        "penyelenggara": "provider",
        "duration": "duration",
        "durasi": "duration",
    },
    "publications": {
        "title": "title",
        "judul": "title",
        "publisher": "publisher",
        "penerbit": "publisher",
        "doi": "doi",
        "authors": "authors",
        "penulis": "authors",
    },
}
GROUP = {
    "work-experiences": "experience",
    "internships": "experience",
    "volunteering": "experience",
    "organizations": "organizations",
    "committees": "organizations",
    "achievements": "other",
    "courses": "other",
    "publications": "other",
}
DATED = {
    "education",
    "work-experiences",
    "internships",
    "organizations",
    "committees",
    "volunteering",
    "projects",
}
SINGLE_DATES = {
    "certifications": ("issue_date", "expiration_date"),
    "achievements": ("date",),
    "courses": ("completion_date",),
    "publications": ("publication_date",),
}
PROFICIENCY = {
    "native": "native",
    "bahasa ibu": "native",
    "fluent": "fluent",
    "fasih": "fluent",
    "professional": "professional",
    "profesional": "professional",
    "intermediate": "intermediate",
    "menengah": "intermediate",
    "basic": "basic",
    "dasar": "basic",
}
DESCRIPTIONS = {
    "education",
    "work-experiences",
    "organizations",
    "projects",
    "certifications",
    "achievements",
    "publications",
    "volunteering",
    "courses",
}
POSITIONS = {"work-experiences", "internships"}
CAN_SPLIT = {
    **{"education": "degree", **{cat: "position" for cat in POSITIONS}},
    "organizations": "position",
    "committees": "committee_position",
    "volunteering": "role",
    "certifications": "issuing_organization",
    "courses": "provider",
    "publications": "publisher",
}
PROJECT_CUE = re.compile(r"^(?:project|proyek)\s+(.{2,120}?)\s*[:–—]\s*(.+)", re.I)
FIELD_SEPARATOR = re.compile(r"\s+(?:at|di|[-–—@|])\s+|\s*\|\s*", re.I)


def valid_email(value: str) -> bool:
    try:
        validate_email(value)
    except (ValidationError, ValueError):
        return False
    return True


def urls(text: str) -> Iterable[tuple[str, str]]:
    from urllib.parse import urlsplit

    for match in URL.finditer(text):
        raw = match.group().rstrip(".,;:)]}")
        value = raw if raw.lower().startswith(("https://", "http://")) else "https://" + raw
        try:
            parsed = urlsplit(value)
            if (
                parsed.hostname
                and "." in parsed.hostname
                and not (parsed.username or parsed.password)
            ):
                yield raw, value
        except ValueError:
            continue


def details(lines: list[Line]) -> tuple[list[Item], set[tuple[int, int]]]:
    entries = {}
    used = set()
    has_contact = any(EMAIL.search(line.text) or PHONE.search(line.text) for line in lines)
    for index, line in enumerate(lines):
        if line.section not in {"header", "personal"}:
            continue
        text = line.text
        label, colon, value = text.partition(":")
        mapping = {
            "name": "full_name",
            "full name": "full_name",
            "nama": "full_name",
            "nama lengkap": "full_name",
            "address": "location",
            "alamat": "location",
            "location": "location",
            "lokasi": "location",
            "domisili": "location",
            "headline": "professional_headline",
            "professional headline": "professional_headline",
            "jabatan": "professional_headline",
            "portfolio": "portfolio_url",
            "portofolio": "portfolio_url",
            "website": "website_url",
        }
        candidates = []
        if colon and (field := mapping.get(normalized(label))) and value.strip():
            if not field.endswith("_url"):
                candidates.append((field, value.strip(), value.strip(), "rule_based"))
        elif index == 0 and has_contact and NAME.fullmatch(text) and len(text) <= 100:
            candidates.append(("full_name", text, text, "rule_based"))
        for match in EMAIL.finditer(text):
            if valid_email(match.group()):
                candidates.append(("email", match.group(), match.group(), "regex"))
        for match in PHONE.finditer(text):
            number = match.group()
            digits = re.sub(r"\D", "", number)
            if 8 <= len(digits) <= 15 and not DATE.fullmatch(number) and not EMAIL.search(number):
                candidates.append(("phone", number, number, "regex"))
        for raw, url in urls(text):
            from urllib.parse import urlsplit

            host = (urlsplit(url).hostname or "").casefold().removeprefix("www.")
            field = {"linkedin.com": "linkedin_url", "github.com": "github_url"}.get(host)
            if field is None:
                field = (
                    "portfolio_url"
                    if normalized(label) in {"portfolio", "portofolio"}
                    else "website_url"
                )
            candidates.append((field, raw, url, "regex"))
        for field, raw, value, method in candidates:
            used.add((line.block.id, line.start))
            key = (field, normalized(value))
            evidence = line.evidence(method, raw)
            if key in entries:
                entries[key].evidence.append(evidence)
                continue
            entries[key] = Item(
                category="custom-entries",
                group="personal",
                values={
                    "section_name": "Informasi kontak",
                    "entry_title": field,
                    "description": value,
                },
                evidence=[evidence],
                method=method,
            )
    fields = [key[0] for key in entries]
    for key, entry in entries.items():
        if fields.count(key[0]) > 1:
            entry.status = "needs_clarification"
            entry.notes = ["Multiple source values for this contact field."]
    return list(entries.values()), used


def exact_date(raw: str) -> str | None:
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            return date.fromisoformat(raw).isoformat()
        if match := re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3,10}) (\d{4})", raw):
            day, month, year = match.groups()
            key = month.casefold()[:3]
            number = MONTHS.index(key) + 1 if key in MONTHS else MONTHS_ID.get(key)
            if number:
                return date(int(year), number, int(day)).isoformat()
    except ValueError:
        pass
    return None


DATE_LABELS = {
    "start date": "start_date",
    "started": "start_date",
    "mulai": "start_date",
    "tanggal mulai": "start_date",
    "end date": "end_date",
    "ended": "end_date",
    "tanggal selesai": "end_date",
    "tanggal lulus": "end_date",
    "issue date": "issue_date",
    "issued": "issue_date",
    "diterbitkan": "issue_date",
    "expiration date": "expiration_date",
    "expires": "expiration_date",
    "berlaku sampai": "expiration_date",
    "completion date": "completion_date",
    "publication date": "publication_date",
    "date": "date",
}
ONGOING = {"present", "sekarang", "saat ini", "now"}
RANGE_SEPARATOR = re.compile(r"(?i)\s*(?:[-–—]|to|sampai|hingga|s/?d)\s*")


def add_dates(category: str, lines: list[Line], values: dict) -> tuple[list[str], list[str]]:
    fields = ("start_date", "end_date") if category in DATED else SINGLE_DATES.get(category, ())
    if not fields:
        return [], []
    raw: list[str] = []
    notes = []
    active_field = {
        "education": "is_currently_studying",
        "work-experiences": "is_currently_working",
        "organizations": "is_active",
        "projects": "is_ongoing",
    }.get(category)
    for line in lines:
        label, colon, rest = line.text.partition(":")
        date_key = DATE_LABELS.get(normalized(label)) if colon else None
        source = (
            rest.strip()
            if date_key or (colon and normalized(label) in {"date", "tanggal", "period", "periode"})
            else line.text.strip()
        )
        suffix = re.search(r"\s*[|(]\s*((?:19|20)\d{2}.*)\)?$", source)
        if suffix:
            source = suffix[1].rstrip(")").strip()
        matches = list(DATE.finditer(source))
        if not matches or DATE.sub("", source).strip(" .()|,;:–—-/").casefold() not in {
            "",
            "to",
            "sampai",
            "hingga",
            "s/d",
            "sd",
        }:
            continue
        found = [match.group() for match in matches]
        raw.extend(found)
        range_found = len(matches) == 2 and RANGE_SEPARATOR.fullmatch(
            source[matches[0].end() : matches[1].start()]
        )
        if date_key in fields and len(found) == 1:
            pairs = [(date_key, found[0])]
        elif range_found and len(fields) == 2:
            pairs = list(zip(fields, found, strict=True))
        elif len(found) == 1 and (len(fields) == 1 or category == "certifications"):
            pairs = [(fields[0], found[0])]
        else:
            pairs = []
        if not pairs:
            notes.append("Confirm which fields the original dates refer to.")
        for field, value in pairs:
            if normalized(value) in ONGOING and field == "end_date" and active_field:
                values[active_field] = True
            elif parsed := exact_date(value):
                if field in values and parsed != values[field]:
                    notes.append("Conflicting source dates need confirmation.")
                else:
                    values[field] = parsed
            else:
                notes.append("Confirm the original date representation.")
    return raw, list(dict.fromkeys(notes))


def is_record_start(category: str, line: Line) -> bool:
    text = line.text
    key, colon, _ = text.partition(":")
    if colon and NAMES.get(category, {}).get(normalized(key)) == TITLE[category]:
        return True
    if category == "projects" and PROJECT_CUE.match(text):
        return True
    if colon and normalized(key) in {"position", "posisi"} and category in POSITIONS:
        return True
    return (
        not line.bullet
        and category in CAN_SPLIT
        and (FIELD_SEPARATOR.search(text) is not None and not DATE.search(text))
    )


def records(category: str, lines: list[Line]) -> Iterable[list[Line]]:
    current = []
    for line in lines:
        start = is_record_start(category, line)
        previous_has_start = current and any(is_record_start(category, value) for value in current)
        if current and (
            (start and (previous_has_start or line.separated))
            or (
                line.separated
                and not line.bullet
                and not DATE.search(line.text)
                and not re.match(r"^[^:]{1,35}:", line.text)
            )
            or (
                line.bullet
                and category in SINGLE_DATES.keys() | {"languages"}
                and not re.match(r"^(?:issuer|penerbit|provider|date|tanggal)\s*:", line.text, re.I)
            )
            or category == "languages"
        ):
            yield current
            current = []
        current.append(line)
    if current:
        yield current


def generic_item(lines: list[Line], group: str, title: str, section: str) -> Item:
    return Item(
        category="custom-entries",
        group=group,
        values={
            "entry_title": title[:255],
            "section_name": section,
            "description": "\n".join(line.text for line in lines)[:12000],
        },
        evidence=[line.evidence("rule_based") for line in lines],
        method="rule_based",
        status="needs_clarification" if group == "other" else "pending_review",
    )


def education_line(text: str, values: dict) -> None:
    degree = re.match(
        r"^(S[123]|D[1-4]|bachelor(?:'s)?|master(?:'s)?|doctorate|ph\.?d\.?|sarjana|magister|diploma)"
        r"(?:\s+(?:of|in)\s+|\s+)(.+)$",
        text,
        re.I,
    )
    if degree:
        values.setdefault("degree", degree[1])
        values.setdefault("field_of_study", degree[2])
    if gpa := re.search(
        r"\b(?:GPA|IPK)\s*:?\s*(\d{1,3}(?:[.,]\d+)?)"
        r"(?:\s*/\s*(\d{1,3}(?:[.,]\d+)?))?",
        text,
        re.I,
    ):
        values["gpa"] = float(gpa[1].replace(",", "."))
        if gpa[2]:
            values["gpa_scale"] = float(gpa[2].replace(",", "."))


def field_value(category: str, label: str, value: str, values: dict) -> bool:
    catalog = NAMES.get(category, {})
    common = {
        "position": "position",
        "posisi": "position",
        "location": "location",
        "lokasi": "location",
        "description": "description",
        "deskripsi": "description",
    }
    if category not in {"education", "work-experiences", "internships", "organizations"}:
        common = {}
    if category == "internships":
        common.pop("description")
    field = catalog.get(label) or common.get(label)
    if field:
        if field in {"technologies_used", "authors"}:
            values.setdefault(field, []).extend(
                x.strip() for x in re.split(r"[,;]", value) if x.strip()
            )
        else:
            values.setdefault(field, value)
        return True
    if label in {"responsibilities", "tanggung jawab", "duties", "tugas"} and (
        category in DATED - {"education"}
    ):
        values.setdefault("responsibilities", []).append(value[:500])
        return True
    if label in {"achievements", "prestasi", "pencapaian", "outcome", "hasil"} and (
        category in DATED or category == "education"
    ):
        values.setdefault("achievements", []).append(value)
        return True
    return False


def category_item(category: str, lines: list[Line]) -> Item:
    values: dict = {}
    descriptions: list[str] = []
    title = TITLE[category]
    for index, line in enumerate(lines):
        text = line.text.strip()
        if not text:
            continue
        key, colon, value = text.partition(":")
        if category == "education":
            education_line(text, values)
        if (
            colon
            and value.strip()
            and field_value(category, normalized(key), value.strip(), values)
        ):
            continue
        if category == "projects" and (project := PROJECT_CUE.match(text)):
            values.setdefault(title, project[1])
            descriptions.append(project[2])
            continue
        if DATE.search(text) and not DATE.sub("", text).strip(" .()|,;:–—-/"):
            continue
        if category == "education" and (
            re.match(
                r"^(?:gpa|ipk|S[123]\b|D[1-4]\b|bachelor|master|diploma|sarjana|magister)",
                text,
                re.I,
            )
        ):
            continue
        found_urls = list(urls(text))
        url_fields = {
            "projects": "project_url",
            "certifications": "credential_url",
            "work-experiences": "company_website",
            "achievements": "supporting_url",
            "publications": "url",
            "courses": "certificate_url",
        }
        for _, url in found_urls:
            candidate = (
                "repository_url"
                if category == "projects"
                and re.match(r"(?i)^https?://(?:www\.)?(?:github|gitlab|bitbucket)\.", url)
                else url_fields.get(category)
            )
            if candidate:
                values.setdefault(candidate, url)
        if found_urls and normalized(text) == normalized(found_urls[0][0]):
            continue
        if title not in values:
            header = re.split(r"\s+(?:\||[–—])\s+(?=\d{4})", text, maxsplit=1)[0]
            if category == "languages":
                parts = re.split(r"\s*[:|–—-]\s*|\s*\(", header, maxsplit=1)
                values[title] = parts[0].strip()
                if len(parts) > 1 and (level := PROFICIENCY.get(normalized(parts[1].rstrip(")")))):
                    values["proficiency"] = level
            elif (
                category in CAN_SPLIT
                and (parts := FIELD_SEPARATOR.split(header, maxsplit=1))
                and len(parts) > 1
            ):
                values[title], values[CAN_SPLIT[category]] = (part.strip() for part in parts)
                if category in POSITIONS:
                    values["company_name" if category == "work-experiences" else "company"] = (
                        values.pop("position")
                    )
                    values["position"] = parts[0].strip()
            else:
                values[title] = header
        elif index and line.bullet and category in DATED and category != "education":
            values.setdefault("responsibilities", []).append(text[:500])
        elif index:
            descriptions.append(text)
    if descriptions and category in DESCRIPTIONS:
        values["description"] = "\n".join(filter(None, [values.get("description"), *descriptions]))[
            :12000
        ]
    if descriptions and category == "committees":
        values["event_description"] = "\n".join(descriptions)[:12000]
    if descriptions and category == "internships":
        values.setdefault("responsibilities", []).extend(text[:500] for text in descriptions)
    raw_dates, notes = add_dates(category, lines, values)
    if category == "education" and values.get("gpa") is not None and "gpa_scale" not in values:
        notes.append("Confirm the GPA scale before importing.")
    required = {
        "work-experiences": "company_name",
        "internships": "company",
        "languages": "proficiency",
    }
    if not values.get(title) or (category in required and not values.get(required[category])):
        notes.append("Complete the required fields before importing.")
    return Item(
        category=category,
        group=GROUP.get(category, category),
        values=values,
        evidence=[line.evidence("rule_based") for line in lines],
        method="rule_based",
        status="needs_clarification" if notes else "pending_review",
        raw_dates=raw_dates,
        notes=notes,
    )


def extract_entities(lines: list[Line]) -> list[Item]:
    from itertools import groupby

    items, used = details(lines)
    for (category, heading), group in groupby(lines, key=lambda line: (line.section, line.heading)):
        section = list(group)
        if category in TITLE:
            items.extend(category_item(category, record) for record in records(category, section))
        elif category == "summary":
            items.append(generic_item(section, "personal", "Professional summary", "Ringkasan CV"))
        elif category in {"unclassified", "header", "personal"}:
            remaining = []
            for line in section:
                if (line.block.id, line.start) in used:
                    continue
                if PROJECT_CUE.match(line.text):
                    items.append(category_item("projects", [line]))
                else:
                    remaining.append(line)
            if remaining:
                items.append(generic_item(remaining, "other", heading, "Informasi CV"))
    return items
