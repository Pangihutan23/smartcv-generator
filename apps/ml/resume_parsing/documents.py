"""Bounded, text-only extraction from PDF and DOCX."""

import io
import re
import unicodedata
from pathlib import PurePosixPath, PureWindowsPath
from zipfile import BadZipFile, ZipFile

import pymupdf
from docx import Document as WordDocument
from docx.opc.exceptions import OpcError
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml import etree

from .schemas import Block, Document, Limits, ParseError

PDF_HEADER = re.compile(rb"%PDF-\d\.\d(?:\r|\n)")
MIMES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
MAIN = "word/document.xml"
OFFICE_RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def validate_upload(name: str, mime: str, data: bytes, limits: Limits) -> str:
    suffix = PureWindowsPath(name or "").suffix.lower().removeprefix(".")
    if suffix not in MIMES or mime not in (MIMES[suffix], "application/octet-stream"):
        raise ParseError("unsupported_format", "Upload a PDF or DOCX file.", 415)
    if len(data) > limits.upload_bytes:
        raise ParseError("file_too_large", "The document exceeds the configured upload limit.", 413)
    if not data:
        raise ParseError("empty_document", "The document is empty.")
    if not (PDF_HEADER.match(data) if suffix == "pdf" else data.startswith(b"PK\x03\x04")):
        raise ParseError("invalid_signature", "The file content does not match its extension.", 415)
    return suffix


class Blocks:
    def __init__(self, limits: Limits):
        self.limits = limits
        self.blocks: list[Block] = []
        self.chars = 0

    def add(self, text: str, **source) -> None:
        if not text.strip():
            return
        self.chars += len(text)
        if self.chars > self.limits.max_chars or len(self.blocks) >= self.limits.max_blocks:
            raise ParseError(
                "document_complexity", "The document exceeds the text complexity limit."
            )
        self.blocks.append(Block(id=len(self.blocks) + 1, text=text, **source))


def extract_pdf(data: bytes, limits: Limits) -> Document:
    collected = Blocks(limits)
    image_only_pages = []
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass or pdf.is_encrypted:
                raise ParseError("encrypted_pdf", "Unlock the PDF before uploading it.")
            if pdf.page_count > limits.pdf_pages:
                raise ParseError("page_limit", "The PDF exceeds the configured page limit.", 413)
            pages = pdf.page_count
            for number, page in enumerate(pdf, start=1):
                before = collected.chars
                for x0, y0, x1, y1, value, _, kind in page.get_text(
                    "blocks",
                    flags=pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES,
                    sort=True,
                ):
                    if kind == 0:
                        collected.add(value, page=number, bounds=(x0, y0, x1, y1))
                if collected.chars - before < 12 and page.get_image_info():
                    image_only_pages.append(number)
    except (RuntimeError, ValueError, OSError) as error:
        raise ParseError("corrupt_pdf", "The PDF could not be read.") from error
    useful = sum(c.isalnum() for block in collected.blocks for c in block.text)
    if image_only_pages and useful < 24:
        raise ParseError("ocr_required", "This scanned PDF needs OCR. Upload a searchable copy.")
    warnings = []
    if image_only_pages:
        pages_text = ", ".join(map(str, image_only_pages))
        warnings.append(f"Pages {pages_text} contain images with little text and may need OCR.")
    return Document(format="pdf", pages=pages, blocks=collected.blocks, warnings=warnings)


def safe_xml(data: bytes) -> etree._Element:
    root = etree.fromstring(
        data, parser=etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    )
    if root.getroottree().docinfo.doctype:
        raise ParseError("unsafe_docx", "The DOCX contains a prohibited XML declaration.")
    return root


def read_word_parts(data: bytes, limits: Limits) -> tuple[dict[str, bytes], dict[str, str]]:
    with ZipFile(io.BytesIO(data)) as source:
        entries = source.infolist()
        if (
            len(entries) > limits.archive_entries
            or sum(entry.file_size for entry in entries) > limits.archive_bytes
        ):
            raise ParseError(
                "archive_limit", "The DOCX archive exceeds the configured limits.", 413
            )
        names: set[str] = set()
        for entry in entries:
            name = entry.filename
            path = PurePosixPath(name)
            if (
                path.is_absolute()
                or "\\" in name
                or ".." in path.parts
                or ":" in name
                or name.casefold() in names
                or entry.flag_bits & 1
                or entry.create_system == 3
                and (entry.external_attr >> 16) & 0o170000 == 0o120000
            ):
                raise ParseError("unsafe_docx", "The DOCX archive contains an unsafe entry.")
            names.add(name.casefold())
        if "[content_types].xml" not in names or MAIN not in names:
            raise ParseError("corrupt_docx", "The archive is missing required Word document parts.")
        content_types = safe_xml(source.read("[Content_Types].xml"))
        parts = {}
        for name in (MAIN, "word/styles.xml", "word/numbering.xml"):
            if name.casefold() in names:
                parts[name] = source.read(name)
                safe_xml(parts[name])
        main_type = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
        )
        if not any(
            part.get("PartName") == "/" + MAIN and part.get("ContentType") == main_type
            for part in content_types
        ):
            raise ParseError("unsupported_format", "Upload a standard DOCX document.", 415)
        targets = {}
        if "word/_rels/document.xml.rels" in names:
            rels = safe_xml(source.read("word/_rels/document.xml.rels"))
            for rel in rels:
                target = rel.get("Target", "")
                if rel.get("Type") == OFFICE_RELS + "/hyperlink" and re.match(
                    r"^https?://[^\s]+$", target, re.I
                ):
                    targets[rel.get("Id", "")] = target
        return parts, targets


def text_package(parts: dict[str, bytes]) -> io.BytesIO:
    """Load the main story and styles without its original relationship graph."""
    buffer = io.BytesIO()
    types = {
        MAIN: "document.main",
        "word/styles.xml": "styles",
        "word/numbering.xml": "numbering",
    }
    overrides = "".join(
        f'<Override PartName="/{name}" ContentType="application/vnd.openxmlformats-'
        f'officedocument.wordprocessingml.{types[name]}+xml"/>'
        for name in parts
    )
    links = "".join(
        f'<Relationship Id="rId{i}" Type="{OFFICE_RELS}/{types[name]}" '
        f'Target="{name.split("/")[-1]}"/>'
        for i, name in enumerate(parts, 1)
        if name != MAIN
    )
    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-'
            f'package.relationships+xml"/>{overrides}</Types>',
        )
        archive.writestr(
            "_rels/.rels",
            f'<Relationships xmlns="{PACKAGE_RELS}"><Relationship Id="rId1" '
            f'Type="{OFFICE_RELS}/officeDocument" Target="{MAIN}"/></Relationships>',
        )
        if links:
            archive.writestr(
                "word/_rels/document.xml.rels",
                f'<Relationships xmlns="{PACKAGE_RELS}">{links}</Relationships>',
            )
        for name, data in parts.items():
            archive.writestr(name, data)
    buffer.seek(0)
    return buffer


def word_paragraph(
    item: Paragraph, ref: str, targets: dict[str, str], collected: Blocks, *, in_table: bool
) -> None:
    name = (item.style.name or "").lower()
    numbered = item._p.find(f"{W}pPr/{W}numPr") is not None
    kind = "heading" if name.startswith("heading") else "text"
    if numbered or name.startswith("list"):
        kind = "list"
    if in_table and kind == "text":
        kind = "table"
    collected.add(item.text, paragraph=ref, kind=kind)
    for index, link in enumerate(item._p.iter(W + "hyperlink"), 1):
        target = targets.get(link.get("{" + OFFICE_RELS + "}id", ""))
        if target and target not in item.text:
            collected.add(target, paragraph=f"{ref}.link{index}", kind=kind)


def word_story(parent, prefix: str, targets: dict[str, str], collected: Blocks, depth=0) -> None:
    if depth > 8:
        raise ParseError("document_complexity", "The DOCX contains too many nested tables.")
    for index, item in enumerate(parent.iter_inner_content(), 1):
        ref = f"{prefix}.{index}" if prefix else str(index)
        if isinstance(item, Paragraph):
            word_paragraph(item, ref, targets, collected, in_table=depth > 0)
        elif isinstance(item, Table):
            seen = set()
            for row, cells in enumerate(item.rows, 1):
                for col, cell in enumerate(cells.cells, 1):
                    if cell._tc in seen:
                        continue
                    seen.add(cell._tc)
                    word_story(cell, f"{ref}.r{row}c{col}", targets, collected, depth + 1)


def extract_docx(data: bytes, limits: Limits) -> Document:
    collected = Blocks(limits)
    try:
        parts, targets = read_word_parts(data, limits)
        doc = WordDocument(text_package(parts))
        word_story(doc, "", targets, collected)
    except (
        BadZipFile,
        etree.LxmlError,
        OpcError,
        KeyError,
        ValueError,
        RuntimeError,
        OSError,
    ) as err:
        raise ParseError("corrupt_docx", "The DOCX could not be read.") from err
    return Document(format="docx", blocks=collected.blocks)


def extract_document(kind: str, data: bytes, limits: Limits) -> Document:
    document = extract_pdf(data, limits) if kind == "pdf" else extract_docx(data, limits)
    if not any(
        unicodedata.category(char)[0] in "LN" for block in document.blocks for char in block.text
    ):
        raise ParseError("empty_document", "The document does not contain readable text.")
    return document
