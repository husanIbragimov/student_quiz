"""Turns uploaded documents into text for AI."""

import zipfile
from collections.abc import Iterator
from pathlib import Path

import docx
import openpyxl
import pptx
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from pypdf import PdfReader

from src.core.config import settings
from src.services.ooxml import WordNumbering, XmlText

# A document is a zip archive: a small one may unpack into gigabytes.
MAX_UNPACKED_BYTES = 200 * 1024 * 1024
# Parsed XML takes about 30 times more memory than the XML itself.
MAX_XML_BYTES = 20 * 1024 * 1024
# One cell in the last column (the 16384th) makes openpyxl build the whole row.
MAX_COLUMNS = 1000
MAX_ROWS = 1_048_576  # Excel's own limit; a damaged file may name a row far beyond it


class DocumentError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code  # file_unreadable | file_too_long
        super().__init__(code)


def read_text(path: Path) -> str:
    """Text of a .docx, .xlsx or .pptx file. Bold or coloured parts come out as **text**."""
    try:
        with zipfile.ZipFile(path) as archive:
            items = archive.infolist()
        unpacked = sum(item.file_size for item in items)
        xml = sum(item.file_size for item in items if "/media/" not in item.filename)
        if unpacked > MAX_UNPACKED_BYTES or xml > MAX_XML_BYTES:
            raise DocumentError("file_unreadable")
        text = READERS[path.suffix](path).strip()
    except DocumentError:
        raise
    except Exception as error:  # a damaged file breaks the parsers in many ways
        raise DocumentError("file_unreadable") from error
    if not text:
        raise DocumentError("file_unreadable")
    return check_length(text)


def check_pdf(path: Path) -> None:
    try:
        reader = PdfReader(path)
        pages = 0 if reader.is_encrypted else len(reader.pages)
    except Exception as error:
        raise DocumentError("file_unreadable") from error
    if not pages:
        raise DocumentError("file_unreadable")
    if pages > settings.AI_MAX_PDF_PAGES:
        raise DocumentError("file_too_long")


def check_length(text: str) -> str:
    if len(text) > settings.AI_MAX_CHARS:
        raise DocumentError("file_too_long")
    return text


# ---------- Formats ----------
def read_docx(path: Path) -> str:
    document = docx.Document(path)
    numbering = next(
        (rel.target_part for rel in document.part.rels.values() if rel.reltype == RT.NUMBERING),
        None,
    )
    lists = WordNumbering(numbering and numbering.element, document.styles.element)
    return XmlText(lists).read(document.element.body)


def read_pptx(path: Path) -> str:
    parts = []
    for number, slide in enumerate(pptx.Presentation(path).slides, start=1):
        parts += [f"--- {number} ---\n", XmlText().read(slide.element)]
        if slide.has_notes_slide and (notes := slide.notes_slide.notes_text_frame):
            parts.append(notes.text + "\n")
    # Slide numbers alone are not text.
    return "".join(parts) if any(part.strip() for part in parts[1::2]) else ""


def read_xlsx(path: Path) -> str:
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        lines, length = [], 0
        for sheet in book.worksheets:
            sheet.reset_dimensions()  # rows are not padded to the size the file claims
            rows = sheet.iter_rows(max_row=MAX_ROWS, max_col=MAX_COLUMNS)
            filled = (
                line for row in distinct(rows) if (line := "\t".join(map(cell_text, row))).strip()
            )
            for index, line in enumerate(filled):
                if index == 0:
                    lines.append(f"--- {sheet.title} ---")
                lines.append(line.rstrip())
                length += len(line)
                if length > settings.AI_MAX_CHARS:
                    raise DocumentError("file_too_long")
        return "\n".join(lines)
    finally:
        book.close()


READERS = {".docx": read_docx, ".xlsx": read_xlsx, ".pptx": read_pptx}


def distinct(rows: Iterator) -> Iterator:
    """Skips missing rows: openpyxl gives the same object for all of them."""
    previous = None
    for row in rows:
        if row is not previous:
            yield row
        previous = row


def cell_text(cell) -> str:
    if cell.value is None:
        return ""
    text = " ".join(str(cell.value).split())
    return f"**{text}**" if text and (cell.font.b or cell.fill.fill_type == "solid") else text
