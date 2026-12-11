import io
import zipfile

import pytest
from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml import parse_xml
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from pptx import Presentation
from pptx.util import Inches
from pypdf import PdfWriter

from src.core.config import settings
from src.services import documents
from src.services.documents import DocumentError, check_pdf, read_text

MATH = (
    '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
    "<m:r><m:t>x</m:t></m:r></m:oMath>"
)
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c4944415408d763f8cfc0000003010100c9fe92ef0000000049454e44ae426082"
)


@pytest.fixture
def docx(tmp_path):
    def save(document) -> str:
        path = tmp_path / "a.docx"
        document.save(path)
        return read_text(path)

    return save


def write_pdf(path, pages=1, password=None):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(100, 100)
    if password:
        writer.encrypt(password)
    writer.write(path)
    return path


def error_code(read, path) -> str:
    with pytest.raises(DocumentError) as error:
        read(path)
    return error.value.code


# ---------- DOCX ----------
def test_docx_keeps_order(docx):
    document = Document()
    document.add_paragraph("1-savol")
    table = document.add_table(1, 2)
    table.cell(0, 0).text, table.cell(0, 1).text = "A-variant", "B-variant"
    document.add_paragraph("2-savol")
    text = docx(document)
    places = [text.index(part) for part in ("1-savol", "A-variant", "B-variant", "2-savol")]
    assert places == sorted(places)
    assert "1-savol\n" in text


@pytest.mark.parametrize("mark", ["bold", "highlight", "underline"])
def test_docx_marks_answers(docx, mark):
    document = Document()
    paragraph = document.add_paragraph("A) ")
    for part in ("Tosh", "kent"):  # Word often splits one word into several runs
        run = paragraph.add_run(part)
        if mark == "highlight":
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        else:
            setattr(run, mark, True)
    assert "A) **Toshkent**" in docx(document)


def test_docx_unmarked_text_stays_plain(docx):
    document = Document()
    document.add_paragraph().add_run("oddiy").bold = False
    assert docx(document) == "oddiy"


def test_docx_keeps_formulas(docx):
    document = Document()
    paragraph = document.add_paragraph("Hisoblang: ")
    paragraph._p.append(parse_xml(MATH))
    text = docx(document)
    assert "Hisoblang: <m:oMath>" in text
    assert "<m:t>x</m:t>" in text


def test_docx_shows_where_images_are(docx):
    document = Document()
    document.add_paragraph("Rasmga qarang")
    document.add_picture(io.BytesIO(PNG))
    assert "[image]" in docx(document)


# ---------- XLSX, PPTX ----------
def test_xlsx(tmp_path):
    book = Workbook()
    sheet = book.active
    sheet.title = "Tarix"
    sheet.append(["savol", "javob", None, 5])
    sheet["B1"].font = Font(bold=True)
    sheet["D1"].fill = PatternFill("solid", fgColor="FFFF00")
    book.create_sheet("Fizika").append(["kuch"])
    book.save(tmp_path / "a.xlsx")
    text = read_text(tmp_path / "a.xlsx")
    assert "savol\t**javob**\t\t**5**" in text
    assert text.index("Tarix") < text.index("Fizika") < text.index("kuch")


def test_xlsx_with_a_far_cell_is_fast(tmp_path):
    book = Workbook()
    book.active["XFD1048576"] = "uzoq"
    book.active["A1"] = "yaqin"
    book.save(tmp_path / "a.xlsx")
    assert "yaqin" in read_text(tmp_path / "a.xlsx")


def test_pptx(tmp_path):
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    box = slide.shapes.add_textbox(0, 0, Inches(1), Inches(1))
    box.text_frame.text = "Poytaxt?"
    box.text_frame.add_paragraph().add_run().text = "Toshkent"
    box.text_frame.paragraphs[1].runs[0].font.bold = True
    table = slide.shapes.add_table(1, 2, 0, 0, Inches(1), Inches(1)).table
    table.cell(0, 0).text, table.cell(0, 1).text = "bir", "ikki"
    slide.notes_slide.notes_text_frame.text = "izoh"
    deck.save(tmp_path / "a.pptx")
    text = read_text(tmp_path / "a.pptx")
    assert "Poytaxt?\n**Toshkent**\n" in text
    assert "bir | ikki" in text
    assert "izoh" in text


# ---------- Bad files ----------
@pytest.mark.parametrize("extension", ["docx", "xlsx", "pptx"])
def test_broken_file(tmp_path, extension):
    path = tmp_path / f"a.{extension}"
    path.write_bytes(b"PK\x03\x04axlat")
    assert error_code(read_text, path) == "file_unreadable"


def test_another_zip_is_not_a_document(tmp_path):
    with zipfile.ZipFile(tmp_path / "a.docx", "w") as archive:
        archive.writestr("a.txt", "salom")
    assert error_code(read_text, tmp_path / "a.docx") == "file_unreadable"


def test_empty_text(tmp_path):
    Document().save(tmp_path / "a.docx")
    assert error_code(read_text, tmp_path / "a.docx") == "file_unreadable"


def test_too_long(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "AI_MAX_CHARS", 10)
    document = Document()
    document.add_paragraph("o" * 11)
    document.save(tmp_path / "a.docx")
    assert error_code(read_text, tmp_path / "a.docx") == "file_too_long"


def test_zip_bomb(tmp_path, monkeypatch):
    document = Document()
    document.add_paragraph("salom")
    document.save(tmp_path / "a.docx")
    monkeypatch.setattr(documents, "MAX_UNPACKED_BYTES", 100)
    assert error_code(read_text, tmp_path / "a.docx") == "file_unreadable"


# ---------- PDF ----------
def test_pdf_pages(tmp_path, monkeypatch):
    path = write_pdf(tmp_path / "a.pdf", pages=2)
    check_pdf(path)
    monkeypatch.setattr(settings, "AI_MAX_PDF_PAGES", 1)
    assert error_code(check_pdf, path) == "file_too_long"


def test_pdf_encrypted(tmp_path):
    path = write_pdf(tmp_path / "a.pdf", password="sir")
    assert error_code(check_pdf, path) == "file_unreadable"


def test_pdf_broken(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(b"%PDF-axlat")
    assert error_code(check_pdf, path) == "file_unreadable"
