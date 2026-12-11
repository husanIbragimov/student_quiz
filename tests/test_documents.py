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


# ---------- Meaning is kept ----------
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def test_docx_powers_and_indexes(docx):
    document = Document()
    paragraph = document.add_paragraph("2")
    paragraph.add_run("8").font.superscript = True
    paragraph.add_run(" H")
    paragraph.add_run("2").font.subscript = True
    assert docx(document) == "2^{8} H_{2}"


@pytest.mark.parametrize(
    ("xml", "text"),
    [
        ('<w:sym w:font="Symbol" w:char="F061"/>', "α"),
        ('<w:sym w:font="Symbol" w:char="F0AE"/>', "→"),
        ('<w:sym w:font="Arial" w:char="03B2"/>', "β"),
        ('<w:sym w:font="Wingdings" w:char="F0FC"/>', "[symbol]"),
        ("<w:t>5</w:t><w:noBreakHyphen/><w:t>3</w:t>", "5-3"),
        ("<w:t></w:t>", "α"),
    ],
)
def test_docx_symbols(docx, xml, text):
    document = Document()
    document.add_paragraph()._p.append(parse_xml(f"<w:r {W}>{xml}</w:r>"))
    assert docx(document) == text


def test_docx_numbering(docx):
    document = Document()
    numbering = document.part.numbering_part.element
    numbering.insert(
        0,
        parse_xml(
            f'<w:abstractNum {W} w:abstractNumId="77">'
            '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/>'
            '<w:lvlText w:val="%1."/></w:lvl>'
            '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="upperLetter"/>'
            '<w:lvlText w:val="%2)"/></w:lvl>'
            '<w:lvl w:ilvl="2"><w:start w:val="1"/><w:numFmt w:val="bullet"/>'
            '<w:lvlText w:val=""/></w:lvl></w:abstractNum>'
        ),
    )
    numbering.append(parse_xml(f'<w:num {W} w:numId="77"><w:abstractNumId w:val="77"/></w:num>'))
    for text, level in [("s1", 0), ("a", 1), ("b", 1), ("s2", 0), ("c", 1), ("d", 2)]:
        properties = document.add_paragraph(text)._p.get_or_add_pPr()
        properties.append(
            parse_xml(f'<w:numPr {W}><w:ilvl w:val="{level}"/><w:numId w:val="77"/></w:numPr>')
        )
    assert docx(document).split("\n") == ["1. s1", "A) a", "B) b", "2. s2", "A) c", "- d"]


def test_docx_numbering_from_a_style(docx):
    document = Document()
    for text in ("bir", "ikki"):
        document.add_paragraph(text, style="List Number")
    assert docx(document).split("\n") == ["1. bir", "2. ikki"]


def test_pptx_powers_and_numbering(tmp_path):
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    frame = slide.shapes.add_textbox(0, 0, Inches(1), Inches(1)).text_frame
    frame.text = "x"
    power = frame.paragraphs[0].add_run()
    power.text = "2"
    power._r.get_or_add_rPr().set("baseline", "30000")
    for text in ("bir", "ikki"):
        paragraph = frame.add_paragraph()
        paragraph.text = text
        paragraph._p.get_or_add_pPr().append(
            parse_xml(
                '<a:buAutoNum xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
                ' type="alphaUcParenR"/>'
            )
        )
    deck.save(tmp_path / "a.pptx")
    assert "x^{2}\nA) bir\nB) ikki" in read_text(tmp_path / "a.pptx")


# ---------- Hostile files ----------
def test_huge_xml_is_not_parsed(tmp_path, monkeypatch):
    document = Document()
    document.add_paragraph("salom")
    document.save(tmp_path / "a.docx")
    monkeypatch.setattr(documents, "MAX_XML_BYTES", 100)
    assert error_code(read_text, tmp_path / "a.docx") == "file_unreadable"


def test_xlsx_wide_rows_are_cheap(tmp_path, monkeypatch):
    book = Workbook()
    book.active["XFD1"] = "uzoq"
    book.save(tmp_path / "a.xlsx")
    seen = []
    original = documents.cell_text
    monkeypatch.setattr(documents, "cell_text", lambda cell: seen.append(1) or original(cell))
    assert error_code(read_text, tmp_path / "a.xlsx") == "file_unreadable"
    assert len(seen) <= 1000
