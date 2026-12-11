"""Text of the XML inside Word and PowerPoint files.

The libraries' own `paragraphs` leaves out tables, text boxes, formulas and list numbers.
"""

import re
from collections import defaultdict
from string import ascii_lowercase

from lxml import etree

# Formatting, deleted or moved text and the old copy of what is already in mc:Choice.
SKIPPED_TAGS = {"rPr", "pPr", "trPr", "tblPrEx", "del", "moveFrom", "Fallback", "instrText"}

# Letters of the Symbol font, which keeps them where other fonts keep Latin ones.
SYMBOLS = dict(
    zip(
        "ABCDEFGHIKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
        "ΑΒΧΔΕΦΓΗΙΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖαβχδεφγηιϕκλμνοπθρστυϖωξψζ",
        strict=True,
    )
) | {
    chr(code): symbol
    for code, symbol in {
        0x22: "∀", 0x24: "∃", 0x27: "∋", 0x40: "≅", 0x5C: "∴", 0x5E: "⊥", 0x7E: "∼",
        0xA3: "≤", 0xA5: "∞", 0xAB: "↔", 0xAC: "←", 0xAD: "↑", 0xAE: "→", 0xAF: "↓",
        0xB0: "°", 0xB1: "±", 0xB3: "≥", 0xB4: "×", 0xB5: "∝", 0xB6: "∂", 0xB7: "•",
        0xB8: "÷", 0xB9: "≠", 0xBA: "≡", 0xBB: "≈", 0xC6: "∅", 0xC7: "∩", 0xC8: "∪",
        0xC9: "⊃", 0xCA: "⊇", 0xCC: "⊂", 0xCD: "⊆", 0xCE: "∈", 0xCF: "∉", 0xD0: "∠",
        0xD1: "∇", 0xD5: "∏", 0xD6: "√", 0xD7: "⋅", 0xD8: "¬", 0xD9: "∧", 0xDA: "∨",
        0xDB: "⇔", 0xDE: "⇒", 0xE5: "∑", 0xF2: "∫",
    }.items()
}  # fmt: skip
RUSSIAN = "абвгдежзиклмнопрстуфхцчшщэюя"
ROMAN = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"),
         (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]  # fmt: skip


def local(node) -> str:
    """Tag without its namespace; empty for a comment."""
    return etree.QName(node).localname if isinstance(node.tag, str) else ""


def attribute(node, name: str) -> str | None:
    return next((v for k, v in node.attrib.items() if etree.QName(k).localname == name), None)


def child(node, name: str):
    return next((item for item in node if local(item) == name), None)


def child_value(node, name: str) -> str | None:
    item = None if node is None else child(node, name)
    return None if item is None else attribute(item, "val")


class XmlText:
    def __init__(self, numbering: "WordNumbering | None" = None) -> None:
        self.numbering = numbering
        self.slide_counters: dict[int, int] = {}

    def read(self, root) -> str:
        return self._text(root).replace("****", "")  # one word split into several bold runs

    def _text(self, node) -> str:
        tag = local(node)
        match tag:
            case "t":
                return "".join(map(symbol, node.text or ""))
            case "sym":
                return word_symbol(node)
            case "tab":
                return "\t"
            case "br" | "cr":
                return "\n"
            case "noBreakHyphen":
                return "-"
            case "oMath":
                return formula_xml(node)
            case "blip" | "imagedata":
                return "[image]"
            case "tr":
                cells = (cell for cell in node if local(cell) not in SKIPPED_TAGS)
                return " | ".join(" ".join(self._text(cell).split()) for cell in cells) + "\n"
        if not tag or tag in SKIPPED_TAGS:
            return ""
        # Before the children: a text box may hold paragraphs of its own.
        marker = self._list_marker(node) if tag == "p" else ""
        text = "".join(map(self._text, node))
        if tag == "p":
            return (marker if text.strip() else "") + text + "\n"
        return styled(node, text) if tag == "r" and text.strip() else text

    def _list_marker(self, paragraph) -> str:
        properties = child(paragraph, "pPr")
        if self.numbering:
            return self.numbering.marker(properties)
        return self._slide_marker(properties)

    def _slide_marker(self, properties) -> str:
        auto = None if properties is None else child(properties, "buAutoNum")
        level = int((properties is not None and properties.get("lvl")) or 0)
        keep = level if auto is None else level + 1
        self.slide_counters = {k: v for k, v in self.slide_counters.items() if k < keep}
        if auto is None:
            return ""
        number = self.slide_counters.get(level, int(auto.get("startAt", "1")) - 1) + 1
        self.slide_counters[level] = number
        kind = auto.get("type", "")
        styles = {
            "alphaUc": "upperLetter",
            "alphaLc": "lowerLetter",
            "romanUc": "upperRoman",
            "romanLc": "lowerRoman",
        }
        style = next((s for prefix, s in styles.items() if kind.startswith(prefix)), "decimal")
        return number_text(number, style) + (") " if "Paren" in kind else ". ")


class WordNumbering:
    """Numbers Word draws itself: "1.", "A)". An answer key refers to them."""

    def __init__(self, numbering, styles) -> None:
        self.lists: dict[str, tuple[str, dict[int, tuple[str, str, int]]]] = {}
        self.counters: dict[str, dict[int, int]] = defaultdict(dict)
        self.styles = {
            attribute(style, "styleId"): style for style in styles if local(style) == "style"
        }
        abstract = {}
        for item in numbering if numbering is not None else []:
            if local(item) == "abstractNum":
                abstract[attribute(item, "abstractNumId")] = self._levels(item)
        for item in numbering if numbering is not None else []:
            if local(item) == "num":
                id, base = attribute(item, "numId"), child_value(item, "abstractNumId")
                # Lists of one kind continue each other unless told to start anew.
                restarts = child(item, "lvlOverride") is not None
                self.lists[id] = (f"num{id}" if restarts else f"abs{base}", abstract.get(base, {}))

    @staticmethod
    def _levels(item) -> dict[int, tuple[str, str, int]]:
        return {
            int(attribute(level, "ilvl") or 0): (
                child_value(level, "numFmt") or "decimal",
                child_value(level, "lvlText") or "",
                int(child_value(level, "start") or 1),
            )
            for level in item
            if local(level) == "lvl"
        }

    def marker(self, properties) -> str:
        list_id, level = self._find(properties)
        if list_id not in self.lists:
            return ""
        key, levels = self.lists[list_id]
        style, text, start = levels.get(level, ("bullet", "", 1))
        if style == "bullet":
            return "- "
        counters = self.counters[key]
        counters[level] = counters.get(level, start - 1) + 1
        for deeper in [item for item in counters if item > level]:
            del counters[deeper]

        def number(match: re.Match) -> str:
            index = int(match[1]) - 1
            kind, _, first = levels.get(index, ("decimal", "", 1))
            return number_text(counters.get(index, first), kind)

        return re.sub(r"%(\d)", number, text) + " " if text else ""

    def _find(self, properties) -> tuple[str | None, int]:
        """The list and the level of a paragraph: its own or of its style."""
        own = None if properties is None else child(properties, "numPr")
        style_id = None if properties is None else child_value(properties, "pStyle")
        list_id, level = child_value(own, "numId"), child_value(own, "ilvl")
        for _ in range(20):  # styles are based on one another; a damaged file may loop
            style = self.styles.get(style_id)
            if list_id is not None or style is None:
                break
            style_properties = child(style, "pPr")
            found = None if style_properties is None else child(style_properties, "numPr")
            list_id = child_value(found, "numId")
            level = level or child_value(found, "ilvl")
            style_id = child_value(style, "basedOn")
        return list_id, int(level or 0)


# ---------- Characters ----------
def symbol(char: str) -> str:
    """Letters of the Symbol font are often saved in the private use area."""
    if "" <= char <= "":
        latin = chr(ord(char) - 0xF000)
        return SYMBOLS.get(latin, latin if latin < "\x7f" else "[symbol]")
    return char


def word_symbol(node) -> str:
    code = int(attribute(node, "char") or "0", 16)
    if attribute(node, "font") == "Symbol":
        return symbol(chr(code | 0xF000))
    return "[symbol]" if code < 0x20 or 0xE000 <= code <= 0xF8FF else chr(code)


def number_text(number: int, style: str) -> str:
    number = max(number, 1)
    if style.endswith("Letter") or style.startswith("russian"):
        letters = RUSSIAN if style.startswith("russian") else ascii_lowercase
        repeat, index = divmod(number - 1, len(letters))
        text = letters[index] * min(repeat + 1, 5)
    elif style.endswith("Roman"):
        text = ""
        for value, letters in ROMAN:
            text += letters * min(number // value, 100)
            number %= value
    else:
        return "" if style == "none" else str(number)
    return text.upper() if style.startswith("upper") or style.endswith("Upper") else text


# ---------- Formatting ----------
def styled(run, text: str) -> str:
    style = child(run, "rPr")
    if style is None:
        return text
    align, baseline = child_value(style, "vertAlign"), int(style.get("baseline") or 0)
    if align == "superscript" or baseline > 0:
        text = f"^{{{text}}}"
    elif align == "subscript" or baseline < 0:
        text = f"_{{{text}}}"
    return f"**{text}**" if is_marked(style) else text


def is_marked(style) -> bool:
    """Teachers often mark the right answer: bold, underlined, highlighted or coloured."""
    if style.get("b") == "1" or style.get("u", "none") != "none":  # PowerPoint
        return True
    for item in style:
        value = attribute(item, "val") if isinstance(item.tag, str) else None
        match local(item):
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
