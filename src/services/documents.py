"""Turns uploaded documents into text for AI."""

import re
import zipfile
from pathlib import Path

import docx
import openpyxl
import pptx
from lxml import etree
from pypdf import PdfReader

from src.core.config import settings

# A document is a zip archive: a small one may unpack into gigabytes.
MAX_UNPACKED_BYTES = 200 * 1024 * 1024
# Formatting, deleted text and the old copy of what is already in mc:Choice.
SKIPPED_TAGS = {"rPr", "pPr", "del", "Fallback", "instrText"}


class DocumentError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code  # file_unreadable | file_too_long
        super().__init__(code)


def read_text(path: Path) -> str:
    """Text of a .docx, .xlsx or .pptx file. Bold or coloured parts come out as **text**."""
    try:
        with zipfile.ZipFile(path) as archive:
            unpacked = sum(item.file_size for item in archive.infolist())
        if unpacked > MAX_UNPACKED_BYTES:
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
    return xml_text(docx.Document(path).element.body)


def read_pptx(path: Path) -> str:
    parts = []
    for number, slide in enumerate(pptx.Presentation(path).slides, start=1):
        parts += [f"--- {number} ---\n", xml_text(slide.element)]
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
            rows = (
                line
                for row in sheet.iter_rows()
                if (line := "\t".join(map(cell_text, row))).strip()
            )
            for index, line in enumerate(rows):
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


def cell_text(cell) -> str:
    if cell.value is None:
        return ""
    text = " ".join(str(cell.value).split())
    return f"**{text}**" if text and (cell.font.b or cell.fill.fill_type == "solid") else text


# ---------- XML of Word and PowerPoint ----------
def xml_text(root) -> str:
    """Text in the order it is written, with tables, text boxes and formulas.

    The libraries' own `paragraphs` leaves all of those out.
    """
    return node_text(root).replace("****", "")  # one word split into several bold runs


def node_text(node) -> str:
    if not isinstance(node.tag, str):  # a comment
        return ""
    tag = etree.QName(node).localname
    match tag:
        case "t":
            return node.text or ""
        case "tab":
            return "\t"
        case "br" | "cr":
            return "\n"
        case "oMath":
            return formula_xml(node)
        case "blip" | "imagedata":
            return "[image]"
        case "tr":
            return " | ".join(" ".join(node_text(cell).split()) for cell in node) + "\n"
    if tag in SKIPPED_TAGS:
        return ""
    text = "".join(node_text(child) for child in node)
    if tag == "p":
        return text + "\n"
    if tag == "r" and text.strip() and is_marked(node):
        return f"**{text}**"
    return text


def is_marked(run) -> bool:
    """Teachers often mark the right answer: bold, underlined, highlighted or coloured."""
    for style in run:
        if not isinstance(style.tag, str) or etree.QName(style).localname != "rPr":
            continue
        if style.get("b") == "1" or style.get("u", "none") != "none":  # PowerPoint
            return True
        for item in style:
            if not isinstance(item.tag, str):
                continue
            tag = etree.QName(item).localname
            value = next(
                (v for k, v in item.attrib.items() if etree.QName(k).localname == "val"), None
            )
            match tag:
                case "b" if value not in ("0", "false"):
                    return True
                case "u" | "highlight" if value not in (None, "none"):  # Word
                    return True
                case "color" if value not in (None, "auto", "000000"):
                    return True
                case "highlight" if len(item):  # PowerPoint
                    return True
    return False


def formula_xml(node) -> str:
    xml = etree.tostring(node, encoding="unicode", with_tail=False)
    xml = re.sub(r'\sxmlns:\w+="[^"]*"', "", xml)
    # Fonts of every symbol: ten times longer than the formula itself.
    return re.sub(r"<(m:ctrlPr|m:rPr|w:rPr)\b(?:[^>]*/>|.*?</\1>)", "", xml, flags=re.DOTALL)
