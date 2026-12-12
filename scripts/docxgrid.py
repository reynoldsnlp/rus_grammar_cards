"""Parse word/document.xml tables into a grid model with rich-text cells.

Stdlib only.  Used by convert.py and griddump.py.
"""
import html
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = "{%s}" % W_NS
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"

X_ABOVE = "̽"  # combining x above: the cards' "shifting stress" mark
GRAVE = "̀"

# Inline pictures in the docx are broken-image placeholders for letters carrying
# the shifting-stress mark.  Recovered from the 2013 PDF renderings.
PICTURES = {}
for n in (1, 2, 7, 18, 20, 21, 22, 23):
    PICTURES[n] = "~" + X_ABOVE
for n in (3, 4, 5, 6, 8, 9, 10):
    PICTURES[n] = "и" + X_ABOVE
for n in (11, 55):
    PICTURES[n] = "s" + X_ABOVE
for n in (19, 42, 56):
    PICTURES[n] = "e" + X_ABOVE
for n in (12, 13, 17):
    PICTURES[n] = "е" + X_ABOVE
for n in (14, 16, 54) + tuple(range(27, 35)):
    PICTURES[n] = "о" + X_ABOVE
for n in (15, 24, 25) + tuple(range(35, 42)) + (43, 44, 45, 47, 48, 49, 50, 51, 52, 53):
    PICTURES[n] = "а" + X_ABOVE
for n in (26, 46):
    PICTURES[n] = "я" + X_ABOVE
assert len(PICTURES) == 56, len(PICTURES)

WINGDINGS = {
    "F0DF": "←", "F0E0": "→", "F0E4": "↗",
    "F0F1": "⇧", "F0F2": "⇩", "F0F6": "⬀", "F0F7": "⬃",
}

# Private-use character the docx uses for a combining grave accent.
PUA = {"": GRAVE}


class Run:
    __slots__ = ("text", "b", "i", "u", "sup")

    def __init__(self, text, b=False, i=False, u=False, sup=False):
        self.text, self.b, self.i, self.u, self.sup = text, b, i, u, sup

    def fmt(self):
        return (self.b, self.i, self.u, self.sup)


def _flag(rpr, tag):
    if rpr is None:
        return False
    el = rpr.find(W + tag)
    if el is None:
        return False
    return el.get(W + "val") not in ("0", "false", "none")


def _run_format(r):
    rpr = r.find(W + "rPr")
    sup = False
    if rpr is not None:
        va = rpr.find(W + "vertAlign")
        sup = va is not None and va.get(W + "val") == "superscript"
    return dict(b=_flag(rpr, "b"), i=_flag(rpr, "i"), u=_flag(rpr, "u"), sup=sup)


def paragraph_runs(p):
    """Return list of Run for a w:p, resolving symbols, pictures, fields."""
    runs = []
    in_field_code = False
    for r in p.iter(W + "r"):
        # skip runs inside mc:Fallback (duplicates of mc:Choice content)
        fmt = _run_format(r)
        for child in r:
            tag = child.tag
            if tag == W + "fldChar":
                t = child.get(W + "fldCharType")
                if t == "begin":
                    in_field_code = True
                elif t == "separate":
                    in_field_code = False
            elif tag == W + "instrText":
                continue
            elif in_field_code:
                continue
            elif tag == W + "t":
                s = child.text or ""
                for k, v in PUA.items():
                    s = s.replace(k, v)
                runs.append(Run(s, **fmt))
            elif tag == W + "tab":
                runs.append(Run(" ", **fmt))
            elif tag in (W + "br", W + "cr"):
                runs.append(Run("\n", **fmt))
            elif tag == W + "sym":
                ch = child.get(W + "char")
                if ch not in WINGDINGS:
                    raise ValueError("unknown symbol " + ch)
                runs.append(Run(WINGDINGS[ch], **fmt))
            elif tag == W + "drawing":
                pr = child.find(".//" + WP + "docPr")
                name = pr.get("name", "") if pr is not None else ""
                if name.startswith("Picture "):
                    runs.append(Run(PICTURES[int(name.split()[1])], **fmt))
    return normalize_runs(runs)


# Latin letters that the source uses in place of the Cyrillic letters they
# look like, mostly as precomposed stressed vowels (á é ó ý à è ò ë).
HOMOGLYPHS = dict(zip("aeopcyxkAEOPCYXKMTHB", "аеорсухкАЕОРСУХКМТНВ"))
# Cyrillic letters that are letters of the alphabet in their own right and
# so stay precomposed.
LATIN_OF = {v: k for k, v in HOMOGLYPHS.items()}
KEEP_COMPOSED = {"ё": "ё", "Ё": "Ё", "й": "й", "Й": "Й"}
WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[̀-ͯ])*|[̀-ͯ]+")
WARNED = set()


def _script(ch):
    name = unicodedata.name(ch, "")
    return "cyr" if "CYRILLIC" in name else "lat" if "LATIN" in name else None


def _decompose(ch):
    """Split a precomposed letter into base + combining marks (except ё/й)."""
    if ch in "ёЁйЙ" or not unicodedata.decomposition(ch) or ch.isascii():
        return ch
    d = unicodedata.normalize("NFD", ch)
    return d if len(d) > 1 and unicodedata.category(d[0]).startswith("L") else ch


def normalize_text(s):
    """Write every accent as a combining mark on a true Cyrillic letter."""
    s = "".join(_decompose(c) for c in s)

    def fix(m):
        w = m.group(0)
        # Split the word into runs of one script; marks stay with their letter.
        runs = [[_script(w[0]), w[0]]]
        for c in w[1:]:
            s_ = runs[-1][0] if unicodedata.combining(c) else _script(c)
            if s_ == runs[-1][0]:
                runs[-1][1] += c
            else:
                runs.append([s_, c])
        has_cyr = any(s_ == "cyr" for s_, _ in runs)
        lat_letters = [c for s_, t in runs if s_ == "lat" for c in t if c.isalpha()]
        accented = any(unicodedata.combining(c) for c in w)
        out = []
        for s_, t in runs:
            letters = [c for c in t if c.isalpha()]
            if s_ == "lat" and all(c in HOMOGLYPHS for c in letters) and (
                    # Latin lookalikes inside a Cyrillic word (полторá), or a
                    # lone stressed vowel such as the ending ~ó
                    has_cyr or (accented and len(lat_letters) == len(letters))):
                t = "".join(HOMOGLYPHS.get(c, c) for c in t)
            elif (s_ == "cyr" and len(letters) == 1 and len(t) == 1
                  and lat_letters and not accented and t in LATIN_OF):
                t = LATIN_OF[t]  # a stray Cyrillic letter in English (nо)
            elif s_ == "lat" and has_cyr and w not in WARNED:
                WARNED.add(w)
                print("note: Latin letters kept in mixed word:", w)
            out.append(t)
        w = "".join(out)
        for k, v in KEEP_COMPOSED.items():
            w = w.replace(k, v)
        return w

    s = WORD.sub(fix, s)
    # A mark with no letter to sit on (e.g. январь ́ = "stress on the ending")
    # goes on a no-break space so HTML whitespace handling cannot remove it.
    return re.sub(r"[ \t](?=[̀-ͯ])", " ", s)


def normalize_runs(runs):
    """normalize_text across a paragraph, keeping each run's formatting.

    Words may be split across runs (e.g. a bold stressed vowel), so the
    whole paragraph is normalized at once and then cut back into runs.
    """
    pieces = [(i, "".join(_decompose(c) for c in r.text)) for i, r in enumerate(runs)]
    owner = [i for i, t in pieces for _ in t]
    text = "".join(t for _, t in pieces)
    new = normalize_text(text)
    if len(new) != len(text):  # only ё/й recomposition changes length
        new_owner, j = [], 0
        for ch in new:
            new_owner.append(owner[j])
            j += 2 if ch in "ёЁйЙ" and text[j] not in "ёЁйЙ" else 1
        owner = new_owner
    texts = [""] * len(runs)
    for ch, i in zip(new, owner):
        texts[i] += ch
    return [Run(t, *r.fmt()) for t, r in zip(texts, runs) if t]


class Cell:
    def __init__(self, tc, col, span):
        self.col = col
        self.span = span
        self.rowspan = 1
        pr = tc.find(W + "tcPr")
        self.vmerge = None
        self.fill = None
        if pr is not None:
            v = pr.find(W + "vMerge")
            if v is not None:
                self.vmerge = v.get(W + "val") or "continue"
            sh = pr.find(W + "shd")
            if sh is not None:
                f = sh.get(W + "fill")
                if f and f not in ("auto", "FFFFFF"):
                    self.fill = f.upper()
        self.paras = [paragraph_runs(p) for p in tc.findall(W + "p")]

    @property
    def end(self):
        return self.col + self.span

    def text(self):
        return "\n".join("".join(r.text for r in p) for p in self.paras).strip()

    def __repr__(self):
        return f"Cell(c{self.col}+{self.span} rs{self.rowspan} {self.text()[:20]!r})"


class Table:
    def __init__(self, tbl, index):
        self.index = index
        self.widths = [int(g.get(W + "w")) for g in tbl.find(W + "tblGrid").findall(W + "gridCol")]
        self.ncols = len(self.widths)
        self.edges = [0]
        for w in self.widths:
            self.edges.append(self.edges[-1] + w)
        self.rows = []
        for tr in tbl.findall(W + "tr"):
            col = 0
            trpr = tr.find(W + "trPr")
            if trpr is not None:
                gb = trpr.find(W + "gridBefore")
                if gb is not None:
                    col = int(gb.get(W + "val"))
            row = []
            for tc in tr.findall(W + "tc"):
                pr = tc.find(W + "tcPr")
                span = 1
                if pr is not None and pr.find(W + "gridSpan") is not None:
                    span = int(pr.find(W + "gridSpan").get(W + "val"))
                row.append(Cell(tc, col, span))
                col += span
            self.rows.append(row)
        # resolve vertical merges into rowspans; drop continuation cells
        for ri, row in enumerate(self.rows):
            for c in row:
                if c.vmerge == "restart":
                    rs = 1
                    for below in self.rows[ri + 1:]:
                        m = next((x for x in below if x.col == c.col and x.span == c.span
                                  and x.vmerge == "continue"), None)
                        if m is None:
                            break
                        rs += 1
                    c.rowspan = rs
        for row in self.rows:
            row[:] = [c for c in row if c.vmerge != "continue"]


def load_body(path):
    """Parse word/document.xml from a .docx file."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    # drop mc:Fallback subtrees so duplicate text-box content disappears
    for parent in root.iter():
        for child in list(parent):
            if child.tag == MC + "Fallback":
                parent.remove(child)
    return root.find(W + "body")


def load_tables(path):
    body = load_body(path)
    return [Table(t, i + 1) for i, t in enumerate(body.findall(W + "tbl"))]


def body_paragraphs(path):
    """Top-level paragraphs with the number of tables preceding them."""
    body = load_body(path)
    out, n = [], 0
    for el in body:
        if el.tag == W + "tbl":
            n += 1
        elif el.tag == W + "p":
            out.append((n, paragraph_runs(el)))
    return out


def _attach_combining(runs):
    """Move leading combining marks onto the previous run (same base letter)."""
    out = []
    for r in runs:
        r = Run(r.text, *r.fmt())
        if out:
            k = 0
            while k < len(r.text) and unicodedata.combining(r.text[k]):
                k += 1
            if k:
                out[-1] = Run(out[-1].text + r.text[:k], *out[-1].fmt())
                r = Run(r.text[k:], *r.fmt())
        if r.text:
            out.append(r)
    return out


def runs_to_html(runs):
    """Merge same-format runs and render inline HTML (b/i/u/sup)."""
    merged = []
    for r in _attach_combining(runs):
        r = Run(re.sub(r"[ \t]{2,}", " ", r.text), *r.fmt())
        if merged and merged[-1].fmt() == r.fmt():
            merged[-1] = Run(merged[-1].text + r.text, *r.fmt())
        else:
            merged.append(Run(r.text, *r.fmt()))
    out = []
    for r in merged:
        s = html.escape(r.text, quote=False).replace("\n", "<br>")
        if not s.strip():
            out.append(s.replace("<br>", "<br>"))
            continue
        # keep surrounding whitespace outside of formatting tags
        lead = s[: len(s) - len(s.lstrip())]
        trail = s[len(s.rstrip()):]
        core = s.strip()
        if r.sup:
            core = f"<sup>{core}</sup>"
        if r.u:
            core = f"<u>{core}</u>"
        if r.i:
            core = f"<i>{core}</i>"
        if r.b:
            core = f"<b>{core}</b>"
        out.append(lead + core + trail)
    return "".join(out)
