"""One-time conversion of old/ReynoldsGrammarCards.docx into per-table HTML pages.

The output was committed as docs/, which is now the master copy. See
scripts/README.md.
"""
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docxgrid import Run, body_paragraphs, load_tables, runs_to_html  # noqa: E402
from typography import fix_text, polish  # noqa: E402
from render import Spec, WARNINGS, attrs, cell_html, render_table, warn  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "old", "ReynoldsGrammarCards.docx")
# docs/ is now the master copy and is edited by hand, so this script must not
# write there: regenerating would overwrite those edits.
if len(sys.argv) != 2:
    sys.exit("usage: python3 scripts/convert.py OUTPUT_DIR  (not docs/; see scripts/README.md)")
OUT = os.path.abspath(sys.argv[1])
if os.path.realpath(OUT) == os.path.realpath(os.path.join(REPO, "docs")):
    sys.exit("refusing to write into docs/: the HTML there is the master copy "
             "and may have been edited since the conversion. Use another directory.")
SITE = "Russian Grammar Cards"
REVISED = "2016-01-22"

T = {t.index: t for t in load_tables(SRC)}
PARAS = body_paragraphs(SRC)


def cell(ti, r, g):
    try:
        return next(c for c in T[ti].rows[r] if c.col == g)
    except StopIteration:
        raise KeyError(f"T{ti} r{r} c{g}")


def chtml(ti, r, g, paras=None):
    return cell_html(cell(ti, r, g), paras)


def para_after(ti):
    """HTML of non-empty top-level paragraphs that directly follow table ti."""
    return [runs_to_html(p).strip() for n, p in PARAS if n == ti and runs_to_html(p).strip()
            and runs_to_html(p).strip() not in ("<br>", "<br><br>", "<br> <br>")]


def rows_cls(mapping):
    """Expand {row or (start, end): cls} into {row: cls}."""
    out = {}
    for k, v in mapping.items():
        if isinstance(k, tuple):
            for r in range(*k):
                out[r] = v
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------- cards ----
CARDS = [
    ("1a", "Cases"), ("1b", "Case Usage"), ("2a", "Verbs"), ("2b", "Verbs"),
    ("3a", "Verb Notes"), ("3b", "Verbs of Motion"), ("4a", "Adjectives"),
    ("4b", "Adjectives"), ("5a", "Prepositions"), ("5b", "Prepositions"),
    ("6a", "Stress"), ("6b", "Stress"), ("7a", "Pronunciation/Spelling"),
    ("7b", ""), ("8a", ""), ("8b", "Conjunctions"), ("9a", "Irregular Nouns"),
    ("9b", "Irregular Nouns"), ("10a", "Numerals"), ("10b", "Numerals"),
]
CARD_NOTES = {k: [] for k, _ in CARDS}
SECTIONS = {k: [] for k, _ in CARDS}  # card -> [(filename, title)]


def page(title, crumbs, body, depth=1, ipa=False):
    up = "../" * depth
    nav = " › ".join(f'<a href="{href}">{html.escape(fix_text(text))}</a>' for href, text in crumbs)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(fix_text(title))} · {SITE}</title>
<link rel="stylesheet" href="{up}style.css">
</head>
<body>
<nav class="breadcrumbs">{nav}</nav>
<main>
{polish(body, ipa=ipa)}
</main>
</body>
</html>
"""


def card_label(card):
    name = dict(CARDS)[card]
    return f"{card} {name}".strip()


def emit(card, num, slug, title, body_html):
    """Write one section page and register it on the card's index."""
    fname = f"{num.lower()}-{slug}.html"
    os.makedirs(os.path.join(OUT, card), exist_ok=True)
    full_title = f"{card}.{num} {title}"
    crumbs = [("../index.html", SITE), ("index.html", card_label(card))]
    with open(os.path.join(OUT, card, fname), "w", encoding="utf-8") as f:
        f.write(page(full_title, crumbs, body_html, ipa=(card, num) == ("7a", "III")))
    SECTIONS[card].append((fname, f"{num}. {title}"))


def tid(card, num, slug):
    return f"t-{card}-{num.lower()}-{slug}"


def tclass(card, num):
    return f"grammar-table card-{card} section-{num.lower()}"


def table_page(card, num, slug, title, spec, before=(), after=()):
    spec.intro = list(before) + spec.intro
    body = [render_table(spec, tid(card, num, slug), tclass(card, num))]
    body.extend(f'<p class="note">{x}</p>' for x in after)
    emit(card, num, slug, title, "\n".join(body))


def make_table(table_id, table_class, caption, cols, head_rows, body_groups, foot=()):
    """Assemble a table from already-rendered rows.

    cols: list of col classes.  head_rows/body rows: list of (row_class, [cell html]).
    body_groups: list of (tbody_class, rows).
    """
    out = []
    if caption:
        out.append(f'<h1 id="{table_id}-title">{caption}</h1>')
    label = f' aria-labelledby="{table_id}-title"' if caption else ""
    out.append(f'<table id="{table_id}" class="{table_class}"{label}>')
    out.append("  <colgroup>" + "".join(f'<col class="{c}">' for c in cols) + "</colgroup>")
    if head_rows:
        out.append("  <thead>")
        out.extend(f'    <tr class="{rc}">' + "".join(cs) + "</tr>" for rc, cs in head_rows)
        out.append("  </thead>")
    for gcls, rows in body_groups:
        out.append(f"  <tbody{attrs(class_=gcls)}>")
        out.extend(f'    <tr class="{rc}">' + "".join(cs) + "</tr>" for rc, cs in rows)
        out.append("  </tbody>")
    out.append("</table>")
    if foot:
        out.append('<div class="footnotes">' + "".join(f"<p>{x}</p>" for x in foot) + "</div>")
    return "\n".join(out)


def td(content, cls, tag="td", **kw):
    return f"<{tag}{attrs(class_=cls, **kw)}>{content}</{tag}>"


def list_page(card, num, slug, title, caption, items, notes=(), cls="items"):
    """Section that is prose in the cards: render as a list, not a table."""
    body = [f"<h1>{caption}</h1>"]
    plain = [re.sub(r"<[^>]+>", "", it[1] if it[0] == "heading" else it[0]) for it in items]
    if len(items) > 8 and max(len(x) for x in plain) < 60:
        cls += " words"
    body.append(render_list(items, cls))
    body.extend(f'<p class="note">{n}</p>' for n in notes)
    emit(card, num, slug, title, "\n".join(body))


def render_list(items, cls="items"):
    """items: list of (html, level) or ('heading', html)."""
    out = [f'<ul class="{cls}">']
    open_sub = False
    for it in items:
        if it[0] == "heading":
            if open_sub:
                out.append("    </ul></li>")
                open_sub = False
            out.append(f'  <li class="subheading">{it[1]}</li>')
            continue
        text, level = it
        if not re.sub(r"<[^>]+>|\s|&nbsp;", "", text):
            continue
        if level == 1:
            if not open_sub:
                # attach nested list to previous item
                out[-1] = out[-1][: -len("</li>")]
                out.append('    <ul class="items">')
                open_sub = True
            out.append(f"      <li>{text}</li>")
        else:
            if open_sub:
                out.append("    </ul></li>")
                open_sub = False
            out.append(f"  <li>{text}</li>")
    if open_sub:
        out.append("    </ul></li>")
    out.append("</ul>")
    return "\n".join(out)


def cell_items(c, split=None):
    """Paragraphs of a cell as list items; leading tab => nested item."""
    items = []
    for p in c.paras:
        raw = "".join(r.text for r in p)
        if not raw.strip():
            continue
        level = 1 if raw.startswith((" ", "\t")) and raw.lstrip() != raw and raw[0] in " \t" and raw.startswith(" ") is False else 0
        level = 1 if p and p[0].text.startswith(" ") and len(p[0].text) - len(p[0].text.lstrip()) == 1 and p[0].text.strip() == "" else level
        h = runs_to_html(p).strip()
        if split:
            for part in re.split(split, h):
                if part.strip():
                    items.append((part.strip(), level))
        else:
            items.append((h, level))
    return items


# ------------------------------------------------------------- 1a cards ----
def card_1a():
    # I. Spelling rules: diagram in the cards, rebuilt as a table.
    head = [("header", [td("After", "letters", "th", scope="col"),
                        td("ы → и", "y-to-i", "th", scope="col"),
                        td("я → а, ю → у", "ya-yu-to-a-u", "th", scope="col"),
                        td("о → е unless stressed", "o-to-e", "th", scope="col")])]
    yes = "✓"
    rows = [
        ("velars", [td("г к х (Velars/Gutturals)", "letters", "th", scope="row"),
                    td(yes, "y-to-i applies"), td(yes, "ya-yu-to-a-u applies"), td("", "o-to-e")]),
        ("hushers", [td("ж ш щ ч (Sibilants/Hushers)", "letters", "th", scope="row"),
                     td(yes, "y-to-i applies"), td(yes, "ya-yu-to-a-u applies"), td(yes, "o-to-e applies")]),
        ("affricate", [td("ц (Affricate)", "letters", "th", scope="row"),
                       td("", "y-to-i"), td(yes, "ya-yu-to-a-u applies"), td(yes, "o-to-e applies")]),
    ]
    caption = chtml(1, 0, 1)
    body = make_table(tid("1a", "I", "spelling-rules"), tclass("1a", "I"), caption,
                      ["letters", "y-to-i", "ya-yu-to-a-u", "o-to-e"], head, [(None, rows)])
    emit("1a", "I", "spelling-rules", "Spelling Rules", body)

    # II. Hard/Soft indicators
    s = Spec(T[1], (0, 4), [(2, "consonant-type"), (3, "no-vowel"), (4, "vowel-a"), (5, "vowel-e"),
                            (6, "vowel-o"), (7, "vowel-u"), (8, "vowel-i")],
             caption=chtml(1, 0, 2), drop=[0], foot=[3], rowclass={1: "hard", 2: "soft", 3: "notes"},
             th_cols={"consonant-type"})
    table_page("1a", "II", "hard-soft-indicators", "Hard/Soft Indicators", s)

    # III. The 6 cases (nouns, adjectives, demonstratives, possessives)
    groups = [(3, 7, "case-nom"), (8, 12, "case-acc"), (13, 17, "case-gen"),
              (18, 22, "case-prep"), (23, 27, "case-dat"), (28, 32, "case-inst")]
    rc = {1: "header", 2: "header", 32: "notes"}
    for g0, _, _ in groups:
        if g0 in (3, 8):
            rc.update({g0: "gender-masc", g0 + 1: "gender-neut", g0 + 2: "gender-fem", g0 + 3: "number-pl"})
        else:
            rc.update({g0: "gender-masc gender-neut", g0 + 1: "gender-masc gender-neut",
                       g0 + 2: "gender-fem", g0 + 3: "number-pl"})
    rc[16] = "number-pl"
    rc[15] = "number-pl"
    rc[14] = "gender-fem"
    rc[13] = "gender-masc gender-neut"
    cols = [(0, "case"), (1, "question-word"), (2, "gender"), (3, "that"), (4, "all"), (5, "this"),
            (6, "possessive-my"), (8, "possessive-our"), (10, "adjective"), (12, "noun"), (14, None)]
    s = Spec(T[2], (0, 33), cols, col_end=15, caption=chtml(2, 0, 0), head=[1, 2],
             drop=[0, 7, 12, 17, 22, 27], foot=[32], foot_mode="row", rowclass=rc, groups=groups)
    table_page("1a", "III", "the-6-cases", "The 6 Cases", s)

    # III. Pronoun columns of the same chart, as their own table.
    t = T[2]
    case_rows = {"case-nom": (3, 7), "case-acc": (8, 12), "case-gen": (13, 17),
                 "case-prep": (18, 22), "case-dat": (23, 27), "case-inst": (28, 32)}
    person = ["person-1", "person-2", "person-3 gender-masc gender-neut", "person-3 gender-fem"]
    groups_out = []
    for case, (r0, r1) in case_rows.items():
        label = cell(2, r0, 0)
        rows = []
        for k, r in enumerate(range(r0, r1)):
            sg = next(c for c in t.rows[r] if c.col == 15)
            pl = next(c for c in t.rows[r] if c.col == 16)
            sg_cls = "number-sg"
            pl_cls = "number-pl"
            if k == 3:
                pl_cls += " none" if cell_html(pl) == "---" else " reflexive"
            cells = []
            if k == 0:
                cells.append(td(cell_html(label), "case", "th", rowspan=4, scope="rowgroup"))
            cells += [td(cell_html(sg), sg_cls), td(cell_html(pl), pl_cls)]
            rows.append((person[k], cells))
        groups_out.append((case, rows))
    head = [("header", [td("Case", "case", "th", scope="col"),
                        td(chtml(2, 1, 15), "number-sg number-pl", "th", colspan=2, scope="colgroup")])]
    foot = [chtml(2, 32, 15)]
    cap = "III. The 6 Cases: Pronouns"
    body = make_table(tid("1a", "III", "pronouns"), tclass("1a", "III"), cap,
                      ["case", "number-sg", "number-pl"], head, groups_out, foot)
    emit("1a", "III", "pronouns", "The 6 Cases: Pronouns", body)


# ------------------------------------------------------------- 1b cards ----
def card_1b():
    names = [(19, "I", "nominative-case", "Nominative Case"),
             (20, "II", "accusative-case", "Accusative Case"),
             (21, "III", "genitive-case", "Genitive Case"),
             (22, "IV", "prepositional-case", "Prepositional Case"),
             (23, "V", "dative-case", "Dative Case"),
             (24, "VI", "instrumental-case", "Instrumental Case")]
    for ti, num, slug, title in names:
        t = T[ti]
        cap_cell = t.rows[0][-1]
        body_cell = t.rows[1][-1]
        list_page("1b", num, slug, title, cell_html(cap_cell), tab_items(body_cell))


def tab_items(c):
    items = []
    for p in c.paras:
        raw = "".join(r.text for r in p)
        if not raw.strip():
            continue
        level = 1 if raw.startswith(" ") and raw.lstrip(" ") != raw and p[0].text.strip() == "" else 0
        # tabs become a single space run at the start of the paragraph
        items.append((runs_to_html(p).strip(), level))
    return items


# ------------------------------------------------------------- 2a cards ----
def card_2a():
    s = Spec(T[3], (0, 5), [(0, None), (1, "label"), (2, "most-verbs"), (3, "sti-stem-d-t"),
                            (4, "zti-zt-sti"), (5, "ch"), (6, "nut"), (7, "eret")],
             caption=chtml(3, 0, 1), drop=[0], head=[1],
             rowclass={1: "header", 2: "past-stem", 3: "endings", 4: "examples"})
    table_page("2a", "I", "past-tense", "Past Tense", s)

    cap = chtml(4, 0, 0)
    rc = rows_cls({1: "header", (2, 16): "stem-type", (16, 20): "stem-type mutates", 20: "stem-type", 21: "notes"})
    s = Spec(T[4], (0, 22), [(0, "conjugation"), (1, "infinitive"), (2, "stem"), (3, "examples"), (4, None)],
             col_end=5, caption=cap + '<br><span class="part">P/F Stems</span>', drop=[0], head=[1], foot=[21],
             rowclass=rc, groups=[(2, 17, "conj-1"), (17, 21, "conj-2")], fill_class={"C0C0C0": "mutates"},
             th_cols={"conjugation"})
    table_page("2a", "II", "present-future-stems", "Present/Future Tense: P/F Stems", s)

    foot2 = chtml(4, 21, 0, [1])
    s = Spec(T[4], (0, 21), [(5, "consonant-group"), (6, "consonant"), (7, "mutation")], col_end=8,
             caption=cap + '<br><span class="part">Mutation</span>', drop=[0], head=[1],
             rowclass=rows_cls({1: "header", (2, 17): "consonant"}),
             groups=[(2, 5, "voiced"), (5, 12, "unvoiced"), (12, 17, "labial")],
             fill_class={"C0C0C0": ""}, th_cols={"consonant-group"})
    s.foot_html = [foot2]
    table_page("2a", "II", "mutation", "Present/Future Tense: Mutation", s)

    s = Spec(T[4], (0, 21), [(9, "number-sg"), (10, "number-pl")], col_end=11,
             caption=cap + '<br><span class="part">Conjugation Endings</span>', drop=[0, 13, 14, 15, 16, 17, 18, 19, 20],
             rowclass={1: "header", 2: "person-1", 3: "person-2", 4: "person-3", 5: "notes",
                       8: "header", 9: "person-1", 10: "person-2", 11: "person-3", 12: "notes"},
             groups=[(1, 8, "conj-1"), (8, 13, "conj-2")],
             td_cells={(5, 9), (12, 9)}, cell_class={(5, 9): "notes", (12, 9): "notes"})
    table_page("2a", "II", "endings", "Present/Future Tense: Conjugation Endings", s)

    foot3 = chtml(4, 21, 0, [2])
    s = Spec(T[4], (0, 21), [(9, "number-sg"), (10, "number-pl")], col_end=11,
             caption=cap + '<br><span class="part">Shifting Stress</span>', drop=list(range(0, 16)), head=[16],
             rowclass={16: "header", 17: "infinitive", 18: "person-1", 19: "person-2", 20: "person-3"})
    s.foot_html = [foot3]
    table_page("2a", "II", "shifting-stress", "Present/Future Tense: Shifting Stress", s)

    # III. memorized stems: a table plus a list of individual verbs
    s = Spec(T[5], (0, 5), [(0, "infinitive"), (1, "stem"), (2, "examples")], caption=chtml(5, 0, 0),
             drop=[0], rowclass=rows_cls({(1, 5): "stem-type"}))
    verbs = []
    for c in T[5].rows[5]:
        for p in c.paras:
            h = runs_to_html(p).strip()
            for part in re.split(r"(?:(?<=\))|(?<=\)</i>))\s+(?=\S)", h):
                if part.strip():
                    verbs.append((part.strip(), 0))
    body = render_table(s, tid("2a", "III", "memorized-stems"), tclass("2a", "III"))
    body += "\n" + render_list(verbs, "items verbs")
    emit("2a", "III", "memorized-stems", "Common ‘Memorized’ P/F Stems", body)


# ------------------------------------------------------------- 2b cards ----
def card_2b():
    s = Spec(T[14], (0, 4), [(0, None), (1, "mood"), (2, "example")], caption=chtml(14, 0, 1), drop=[0],
             foot=[3], rowclass={1: "subjunctive-plain", 2: "subjunctive-conditional"})
    table_page("2b", "I", "subjunctive-mood", "Subjunctive Mood", s)

    s = Spec(T[15], (0, 5), [(0, "form"), (1, "after-consonant"), (2, "after-vowel"), (3, None)],
             caption=chtml(15, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", 2: "most-forms", 3: "verbal-adverb", 4: "participle"})
    table_page("2b", "II", "reflexive-verbs", "“Reflexive” Verbs (~ся)", s, after=[chtml(15, 1, 3)])

    s = Spec(T[16], (0, 9), [(0, None), (1, "stem-ending"), (2, "infinitive"), (3, "stem"), (4, "ending"),
                             (5, "imperative-ty"), (6, "imperative-vy")],
             caption=chtml(16, 0, 0), drop=[0, 1], head=[2, 3], foot=[8],
             rowclass={2: "header", 3: "header", 4: "stem-one-consonant stress-end",
                       5: "stem-one-consonant stress-stem", 6: "stem-two-consonants", 7: "stem-vowel"})
    table_page("2b", "III", "imperative-mood", "Imperative Mood", s, before=[chtml(16, 1, 0)])

    s = Spec(T[17], (0, 6), [(0, "form"), (1, "tense-pres aspect-impf"), (2, "tense-past aspect-pf with-l"),
                             (3, "tense-past aspect-pf without-l")],
             caption=chtml(17, 0, 0), drop=[0], head=[1, 2], foot=[5],
             rowclass={1: "header", 2: "header", 3: "plain", 4: "reflexive"})
    table_page("2b", "IV", "verbal-adverbs", "Verbal Adverbs", s)

    # V. Participles + Past passive participle formation (row 4 holds a note and the subtitle)
    note_html = chtml(18, 4, 0)
    m = re.search(r"\s*Past Passive Participle Formation", note_html)
    note_part, sub_title = note_html[: m.start()].strip(), note_html[m.start():].strip()
    s = Spec(T[18], (0, 4), [(0, "voice"), (1, "tense-pres aspect-impf"), (3, "tense-past")],
             caption=chtml(18, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", 2: "voice-active", 3: "voice-passive"})
    s.foot_html = [note_part]
    table_page("2b", "V", "participles", "Participles", s)
    s = Spec(T[18], (5, 7), [(0, "suffix-tyi"), (2, "suffix-nnyi"), (4, "suffix-ennyi")],
             caption=chtml(18, 0, 0) + f'<br><span class="part">{sub_title}</span>',
             rowclass={5: "formation", 6: "notes"}, td_cells={(6, 2)}, cell_class={(6, 2): "notes"})
    table_page("2b", "V", "past-passive-participle-formation", "Past Passive Participle Formation", s)


# ------------------------------------------------------------- 3a cards ----
def card_3a():
    s = Spec(T[6], (0, 5), [(0, None), (1, "infinitive"), (2, "tense-past")], caption=chtml(6, 0, 1),
             drop=[0], head=[1], rowclass=rows_cls({1: "header", (2, 5): "verb"}))
    table_page("3a", "I", "irregular-past-tense", "Irregular Past Tense Verbs", s)

    cols = []
    for g, v in zip(range(0, 8, 2), ["khotet", "bezhat", "est", "dat"]):
        cols += [(g, f"{v} number-sg"), (g + 1, f"{v} number-pl")]
    s = Spec(T[7], (0, 6), cols, caption=chtml(7, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", 2: "person-1", 3: "person-2", 4: "person-3", 5: "conjugation"},
             td_cells={(5, g) for g in range(8)},
             cell_class={(5, g): "conjugation" for g in range(8)})
    table_page("3a", "II", "irregular-present-future", "Irregular Pres/Fut Verbs", s)

    s = Spec(T[8], (0, 5), [(0, "label"), (1, "bit-vit-lit-pit-shit"), (2, "ekhat"), (3, "dat"), (4, "est")],
             caption=chtml(8, 0, 0), drop=[0], head=[1], foot=[4],
             rowclass={1: "header", 2: "imperative", 3: "examples"})
    table_page("3a", "III", "irregular-imperatives", "Irregular Imperatives", s)

    s = Spec(T[9], (0, 7), [(0, "present-verbal-adverb"), (1, "past-forms")], caption=chtml(9, 0, 0),
             drop=[0], head=[1], rowclass=rows_cls({1: "header", (2, 7): "entry"}),
             fill_class={"E6E6E6": "subheading"}, header_fill=False)
    table_page("3a", "IV", "irregular-verbal-adverbs-participles", "Irregular Verbal Adverbs and Participles", s)

    # V. prefixes: two column pairs, blank prefix = same prefix as above.  Reflow.
    t = T[10]
    entries = []
    for pc, mc in ((0, 1), (2, 3)):
        for r in range(1, 25):
            p, m = cell(10, r, pc), cell(10, r, mc)
            if not m.text() and not p.text():
                continue
            entries.append((cell_html(p), cell_html(m)))
    groups = []
    for p, m in entries:
        if p and (not groups or groups[-1][0] != p):
            groups.append((p, []))
        groups[-1][1].append(m)
    body_groups = []
    for p, meanings in groups:
        rows = []
        for i, m in enumerate(meanings):
            cells = []
            if i == 0:
                cells.append(td(p, "prefix", "th", rowspan=len(meanings), scope="rowgroup"))
            cells.append(td(m, "meaning"))
            rows.append(("meaning", cells))
        body_groups.append(("prefix", rows))
    head = [("header", [td("Prefix", "prefix", "th", scope="col"), td("Meaning", "meaning", "th", scope="col")])]
    body = make_table(tid("3a", "V", "non-directional-prefixes"), tclass("3a", "V"), chtml(10, 0, 0),
                      ["prefix", "meaning"], head, body_groups)
    emit("3a", "V", "non-directional-prefixes", "Non-directional Verb Prefixes", body)


# ------------------------------------------------------------- 3b cards ----
def split_runs(runs, pattern):
    """Split a run list wherever regex `pattern` matches the concatenated text."""
    text = "".join(r.text for r in runs)
    cuts = [(m.start(), m.end()) for m in re.finditer(pattern, text)]
    pieces, pos, idx = [], 0, 0
    bounds = [0] + [x for ab in cuts for x in ab] + [len(text)]
    segs = [(bounds[i], bounds[i + 1]) for i in range(0, len(bounds), 2)]
    for a, b in segs:
        piece = []
        off = 0
        for r in runs:
            ra, rb = off, off + len(r.text)
            lo, hi = max(a, ra), min(b, rb)
            if lo < hi:
                piece.append(Run(r.text[lo - ra: hi - ra], *r.fmt()))
            off = rb
        pieces.append(piece)
    return pieces


def card_3b():
    CARD_NOTES["3b"].append(chtml(31, 0, 1))
    t = T[32]
    legend = cell(32, 1, 0)
    verbs = []
    for g in range(4):
        for r in range(1, 5):
            c = next((x for x in t.rows[r] if x.col == g), None)
            if c is None or (r == 1 and g == 0) or not c.text():
                continue
            verbs.append(c)
    rows = []
    for c in verbs:
        paras = [p for p in c.paras if "".join(r.text for r in p).strip()]
        english = runs_to_html(paras[0]).strip()
        multi, uni = [runs_to_html(x).strip() for x in split_runs(paras[1], r"\s+–\s+")]
        parts = [runs_to_html(x).strip() for x in split_runs(paras[2], r"\s{2,}") if runs_to_html(x).strip()]
        pf, stem = parts[0], " ".join(parts[1:])
        rows.append(("verb-pair", [td(english, "english", "th", scope="row"),
                                   td(multi, "multidirectional aspect-impf"),
                                   td(uni, "unidirectional aspect-impf"),
                                   td(pf, "multidirectional aspect-pf"),
                                   td(stem, "stem")]))
    lp = [p for p in legend.paras if "".join(r.text for r in p).strip()]
    l_eng = runs_to_html(lp[0]).strip()
    l_multi, l_uni = [runs_to_html(x).strip() for x in split_runs(lp[1], r"\s+–\s+")]
    l_parts = [runs_to_html(x).strip() for x in split_runs(lp[2], r"\s{2,}") if runs_to_html(x).strip()]
    head = [("header", [td(l_eng, "english", "th", scope="col"),
                        td(l_multi, "multidirectional aspect-impf", "th", scope="col"),
                        td(l_uni, "unidirectional aspect-impf", "th", scope="col"),
                        td(l_parts[0], "multidirectional aspect-pf", "th", scope="col"),
                        td(" ".join(l_parts[1:]), "stem", "th", scope="col")])]
    body = make_table(tid("3b", "I", "imperfectives"), tclass("3b", "I"), chtml(32, 0, 0),
                      ["english", "multidirectional aspect-impf", "unidirectional aspect-impf",
                       "multidirectional aspect-pf", "stem"], head, [(None, rows)], [chtml(32, 5, 0)])
    emit("3b", "I", "imperfectives", "Imperfectives for the 14 Verbs of Motion", body)

    s = Spec(T[33], (0, 8), [(0, "verb"), (1, "tense-past"), (2, "tense-pres"), (3, "tense-fut")],
             caption=chtml(33, 0, 0), drop=[0], head=[1], foot=[7],
             rowclass={1: "header", 2: "multidirectional aspect-impf", 3: "multidirectional aspect-pf",
                       4: "multidirectional aspect-pf", 5: "unidirectional aspect-impf",
                       6: "unidirectional aspect-pf"},
             td_cells={(3, 2), (6, 2)}, cell_class={(3, 2): "note", (6, 2): "none"})
    table_page("3b", "II", "aspect-and-tense", "Verbs of Motion Aspect & Tense", s)

    # III. directional prefixes: a list (row-major) and a stem-change table
    cap_cell = cell(34, 0, 0)
    cap = cell_html(cap_cell, [0])
    intro = [cell_html(cap_cell, [i]) for i in range(1, len(cap_cell.paras)) if cell_html(cap_cell, [i])]
    items = []
    for r in range(1, 6):
        for c in T[34].rows[r]:
            if c.text():
                items.append((cell_html(c), 0))
    body = [f"<h1>{cap}</h1>"] + [f'<p class="note">{x}</p>' for x in intro]
    body.append(render_list(items, "items prefixes"))
    body.append(f'<p class="note">{chtml(34, 6, 0)}</p>')
    emit("3b", "III", "directional-prefixes", "Directional Prefixes", "\n".join(body))

    rows = []
    for c in T[34].rows[8]:
        for p in c.paras:
            if not "".join(r.text for r in p).strip():
                continue
            a, b = [runs_to_html(x).strip() for x in split_runs(p, r"\s*→\s*")]
            rows.append(("stem-change", [td(a, "unprefixed"), td(b, "prefixed")]))
    head = [("header", [td("Verb", "unprefixed", "th", scope="col"),
                        td("With directional prefix", "prefixed", "th", scope="col")])]
    body = make_table(tid("3b", "III", "prefixed-stem-changes"), tclass("3b", "III"),
                      chtml(34, 7, 0), ["unprefixed", "prefixed"], head, [(None, rows)])
    emit("3b", "III", "prefixed-stem-changes", "Directional Prefixes: Stem Changes", body)


# ------------------------------------------------------------- 4a cards ----
def card_4a():
    CARD_NOTES["4a"].append(chtml(11, 0, 1))
    s = Spec(T[11], (1, 9), [(0, "degree"), (2, "attributive"), (3, "predicative")],
             caption=chtml(11, 1, 0), drop=[1], head=[2],
             rowclass={2: "header", 3: "degree-positive", 4: "degree-comparative",
                       5: "degree-comparative exception", 6: "degree-comparative",
                       7: "degree-comparative than", 8: "degree-superlative"},
             td_cells={(5, 3)}, cell_class={(5, 3): "exception"}, th_cols={"degree"})
    table_page("4a", "I", "degree-and-form", "Degree and Form", s)

    s = Spec(T[12], (0, 11), [(0, "positive-long"), (1, "comparative-long"), (2, "comparative-short")],
             caption=chtml(12, 0, 0), drop=[0], head=[1], foot=[10],
             rowclass=rows_cls({1: "header", (2, 10): "adjective"}))
    table_page("4a", "II", "comparative-exceptions", "Comparative Degree Exceptions", s)

    s = Spec(T[13], (0, 3), [(0, "suffix-eishii"), (1, "naibolee")], caption=chtml(13, 0, 0), drop=[0],
             head=[1], rowclass={1: "header", 2: "formation"})
    table_page("4a", "III", "superlative-alternatives", "Superlative Degree Alternative Forms", s)


# ------------------------------------------------------------- 4b cards ----
CASE_COLS = ["case-nom", "case-acc", "case-gen", "case-prep", "case-dat", "case-inst"]


def card_4b():
    CARD_NOTES["4b"].append(chtml(25, 0, 1))
    cols = [(0, "gender")] + [(i + 1, c) for i, c in enumerate(CASE_COLS)]
    gender_rows = {2: "gender-masc", 3: "gender-neut", 4: "gender-fem", 5: "number-pl"}
    s = Spec(T[26], (0, 6), cols, caption=chtml(26, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", **gender_rows})
    s.foot_html = [chtml(26, 6, 0, [0])]
    table_page("4b", "I", "soft-adjectives", "Soft Adjectives", s)
    s = Spec(T[26], (0, 11), cols, caption=chtml(26, 0, 0) + f'<br><span class="part">{chtml(26, 6, 0, [1])}</span>',
             drop=[0, 2, 3, 4, 5, 6], head=[1],
             rowclass={1: "header", 7: "gender-masc", 8: "gender-neut", 9: "gender-fem", 10: "number-pl"})
    table_page("4b", "I", "bozhii-archaic", "Soft Adjectives: Archaic Forms of бо́жий", s)

    s = Spec(T[27], (0, 7), cols, caption=chtml(27, 0, 0), drop=[0], head=[1], foot=[6],
             rowclass={1: "header", **gender_rows})
    table_page("4b", "II", "sam-and-odin", "Сам and Один", s)

    s = Spec(T[28], (0, 6), cols, caption=chtml(28, 0, 0), drop=[0], head=[1], foot=[5],
             rowclass={1: "header", 2: "gender-masc", 3: "gender-fem", 4: "number-pl"})
    table_page("4b", "III", "surname-declension", "Slavic Surname Declension", s)

    list_page("4b", "IV", "substantivized-adjectives", "Substantive/Substantivized Adjectives",
              chtml(29, 0, 0), split_commas(cell(29, 1, 0)))

    s = Spec(T[30], (0, 5), [(0, "label"), (1, "adj-yi-oi"), (2, "adj-nii"), (3, "adj-skii"),
                             (4, "adj-skii-manner")],
             caption=chtml(30, 0, 0), drop=[0], head=[1], foot=[4],
             rowclass={1: "header", 2: "ending", 3: "examples"})
    table_page("4b", "V", "adverb-formation", "Adverb Formation from Adjectives", s)


def split_commas(c):
    """Split a word-list paragraph at commas outside brackets."""
    items = []
    for p in c.paras:
        h = runs_to_html(p).strip()
        if not h:
            continue
        depth, cur = 0, ""
        for ch in h:
            if ch in "([":
                depth += 1
            elif ch in ")]":
                depth -= 1
            if ch == "," and depth == 0:
                items.append((cur.strip(), 0))
                cur = ""
            else:
                cur += ch
        if cur.strip():
            items.append((cur.strip(), 0))
    return items


# ---------------------------------------------------------- 5a/5b cards ----
CASE_LETTER = {"G": "case-gen", "A": "case-acc", "D": "case-dat", "I": "case-inst", "P": "case-prep"}
CASE_WORD = {"genitive": "case-gen", "accusative": "case-acc", "dative": "case-dat",
             "instrumental": "case-inst", "prepositional": "case-prep"}


def gov_case(russian_text):
    t = re.sub(r"<[^>]+>", "", russian_text)
    for w, cls in CASE_WORD.items():
        if t.strip().startswith(w):
            return cls + " no-preposition"
    m = re.search(r"\s([GADIP])\b", t)
    if not m:
        warn(f"no case in {t!r}")
        return "case-unknown"
    return CASE_LETTER[m.group(1)]


def card_5a():
    c = cell(35, 0, 1)
    for i in range(len(c.paras)):
        h = cell_html(c, [i])
        if h:
            CARD_NOTES["5a"].append(h)
    rows = []
    for ec, rc in ((0, 1), (2, 3), (4, 5)):
        for r in range(1, 45):
            e = next((x for x in T[35].rows[r] if x.col == ec), None)
            ru = next((x for x in T[35].rows[r] if x.col == rc), None)
            if e is None or ru is None or (not e.text() and not ru.text()):
                continue
            rh = cell_html(ru)
            rows.append((gov_case(rh), [td(cell_html(e), "english", "th", scope="row"), td(rh, "russian")]))
    head = [("header", [td("English", "english", "th", scope="col"), td("Russian", "russian", "th", scope="col")])]
    body = make_table(tid("5a", "I", "english-russian"), tclass("5a", "I"), "Prepositions: English → Russian",
                      ["english", "russian"], head, [(None, rows)])
    emit("5a", "I", "english-russian", "Prepositions: English → Russian", body)
    # renumber: the 5a card's I) and II) are notes; the table is unnumbered
    SECTIONS["5a"][-1] = ("i-english-russian.html", "Prepositions: English → Russian")


def card_5b():
    c = cell(53, 0, 2)
    for i in range(len(c.paras)):
        h = cell_html(c, [i])
        if h:
            CARD_NOTES["5b"].append(h)
    entries = []
    for rc_, ec in ((0, 1), (2, 3), (4, 5)):
        for r in range(1, 45):
            ru = next((x for x in T[53].rows[r] if x.col == rc_), None)
            e = next((x for x in T[53].rows[r] if x.col == ec), None)
            if e is None or ru is None or (not e.text() and not ru.text()):
                continue
            entries.append((cell_html(ru), cell_html(e)))
    groups = []
    for ru, e in entries:
        if ru and (not groups or groups[-1][0] != ru):
            groups.append((ru, []))
        groups[-1][1].append(e)
    body_groups = []
    for ru, senses in groups:
        case = gov_case(ru)
        rows = []
        for i, e in enumerate(senses):
            cells = []
            if i == 0:
                cells.append(td(ru, "russian", "th", rowspan=len(senses), scope="rowgroup"))
            cells.append(td(e, "english"))
            rows.append((case, cells))
        body_groups.append((case, rows))
    head = [("header", [td("Russian", "russian", "th", scope="col"), td("English", "english", "th", scope="col")])]
    body = make_table(tid("5b", "I", "russian-english"), tclass("5b", "I"), "Prepositions: Russian → English",
                      ["russian", "english"], head, body_groups)
    emit("5b", "I", "russian-english", "Prepositions: Russian → English", body)
    SECTIONS["5b"][-1] = ("i-russian-english.html", "Prepositions: Russian → English")


# ------------------------------------------------------------- 6a cards ----
def card_6a():
    CARD_NOTES["6a"].append("<b>s</b>=stem, <b>e</b>=ending")
    s = Spec(T[36], (0, 8), [(0, None), (1, "case"), (2, "pattern-a"), (3, "pattern-b"), (4, "pattern-c"),
                             (5, "pattern-d"), (6, None)],
             caption=chtml(36, 0, 1), drop=[0], head=[1],
             rowclass={1: "header", 2: "case-nom", 3: "case-acc-inan", 4: "case-gen", 5: "case-prep",
                       6: "case-dat", 7: "case-inst"})
    table_page("6a", "I", "noun-stress-patterns", "Nouns: 4 Possible Patterns", s, after=[chtml(36, 1, 6)])

    s = Spec(T[37], (0, 10), [(0, "name"), (1, "notation"), (2, "number-sg"), (3, "number-pl"),
                              (4, "quantity"), (5, "examples")],
             caption=chtml(37, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", 2: "stress-stem", 3: "stress-end", 4: "stress-shifting-to-end",
                       5: "stress-shifting-to-stem", 6: "stress-anomalous-stem", 7: "stress-anomalous-end",
                       8: "stress-shifting-acc-retraction", 9: "stress-anomalous-acc-retraction"},
             th_cols={"name"})
    table_page("6a", "II", "noun-stress-patterns-by-word", "Nouns: Stress Patterns", s)

    s = Spec(T[38], (0, 7), [(0, "gender"), (1, "stress-shifting"), (2, None)], caption=chtml(38, 0, 0),
             drop=[0], head=[1], foot=[6],
             rowclass={1: "header", 2: "gender-masc", 3: "gender-neut", 4: "gender-fem", 5: "number-pl"})
    table_page("6a", "III", "past-verbs-shifting-stress", "Past Verbs: Shifting Stress", s,
               after=[chtml(38, 1, 2)])

    s = Spec(T[39], (0, 7), [(0, "person"), (1, "stress-shifting number-sg"), (2, "stress-shifting number-pl"),
                             (3, None)],
             caption=chtml(39, 0, 0), drop=[0], head=[1, 2], foot=[6],
             rowclass={1: "header", 2: "header", 3: "person-1", 4: "person-2", 5: "person-3"})
    table_page("6a", "IV", "pres-fut-verbs-shifting-stress", "Pres/Fut Verbs: Shifting Stress", s,
               after=[chtml(39, 1, 3)])


# ------------------------------------------------------------- 6b cards ----
def card_6b():
    s = Spec(T[51], (0, 11), [(0, "case"), (1, "stress-stem number-sg"), (2, "stress-stem number-pl"),
                              (3, "stress-end number-sg"), (4, "stress-end number-pl"), (5, None)],
             col_end=6, caption=chtml(51, 0, 0), drop=[0], head=[1, 2, 3],
             rowclass={1: "header", 2: "header", 3: "header", 4: "case-nom", 5: "case-acc-inan",
                       6: "case-gen", 7: "case-prep", 8: "case-dat", 9: "case-inst", 10: "examples"})
    table_page("6b", "I", "long-form-adjectives", "Long-form Adjectives: Always Fixed", s)

    s = Spec(T[51], (0, 11), [(6, "gender"), (7, "stress-stem"), (8, "stress-end"), (9, "stress-shifting")],
             caption=chtml(51, 0, 6), drop=[0], head=[1], foot=[6],
             rowclass={1: "header", 2: "gender-masc", 3: "gender-neut", 4: "gender-fem", 5: "number-pl"})
    table_page("6b", "II", "short-form-adjectives", "Short-form Adjectives", s)

    s = Spec(T[52], (0, 11), [(0, "notation"), (1, "long-form"), (2, "short-form"), (3, "examples")],
             caption=chtml(52, 0, 0), drop=[0], head=[1], foot=[7, 8, 9, 10],
             rowclass={1: "header", 2: "long-stem short-stem", 3: "long-end short-end",
                       4: "long-stem short-shifting", 5: "long-end short-shifting", 6: "long-stem short-end"})
    table_page("6b", "III", "long-short-combinations", "Long-/Short-form Combinations", s)


# ------------------------------------------------------------- 7a cards ----
def card_7a():
    cols = [(0, None), (1, "voicing")] + [(g, "parallel") for g in range(2, 8)] + \
           [(g, "individual") for g in range(8, 12)] + [(12, None)]
    s = Spec(T[40], (0, 5), cols, caption=chtml(40, 0, 1), drop=[0], head=[1], foot=[4],
             rowclass={1: "header", 2: "voiced", 3: "unvoiced"})
    table_page("7a", "I", "consonants", "Consonants", s, after=[chtml(40, 0, 12)])

    s = Spec(T[41], (0, 10), [(0, "label"), (1, "voicing written"), (2, "voicing pronounced"),
                              (3, "softness written"), (4, "softness pronounced")],
             caption=chtml(41, 0, 0), drop=[0], head=[1, 2], foot=[9],
             rowclass=rows_cls({1: "header", 2: "header", (3, 9): "example"}))
    table_page("7a", "II", "assimilation", "Assimilation", s)

    s = Spec(T[42], (0, 9), [(0, "vowel"), (1, "pretonic-2"), (2, "pretonic-1"), (3, "stressed"),
                             (4, "posttonic")],
             caption=chtml(42, 0, 0), drop=[0, 1], head=[2, 3], foot=[8],
             rowclass={2: "header", 3: "header", 4: "vowel-o", 5: "vowel-a", 6: "vowel-e", 7: "vowel-ya"})
    table_page("7a", "III", "special-vowel-pronunciation", "Special Vowel Pronunciation", s,
               before=[chtml(42, 1, 0)])

    emit("7a", "IV", "hard-soft-pronunciation", "Hard vs. Soft Pronunciation",
         f"<h1>{chtml(43, 0, 0)}</h1>\n<p>{chtml(43, 1, 0)}</p>")

    s = Spec(T[44], (0, 5), [(0, "label"), (1, "hard-sign"), (2, "hard-sign"), (3, "soft-sign"), (4, "soft-sign")],
             caption=chtml(44, 0, 0), drop=[0], head=[1], foot=[4],
             rowclass={1: "header", 2: "spelling", 3: "pronunciation"})
    table_page("7a", "V", "hard-and-soft-sign", "Hard Sign and Soft Sign", s)

    fv = para_after(44)[0]
    m = re.match(r"<b>(VI\. Fleeting vowels)</b>:\s*(.*)", fv, re.S)
    emit("7a", "VI", "fleeting-vowels", "Fleeting Vowels", f"<h1>{m.group(1)}</h1>\n<p>{m.group(2)}</p>")


# ------------------------------------------------------------- 7b cards ----
def card_7b():
    CARD_NOTES["7b"].append(chtml(57, 0, 1))
    unexpected = {(5, 6), (6, 6), (13, 6)}
    rc = {1: "header", 2: "header", 16: "notes"}
    for r, name in zip(range(3, 16), ["who", "what", "what-kind", "which", "whose", "how", "where", "where-to",
                                       "where-from", "when", "how-much", "why", "what-for"]):
        rc[r] = name
    s = Spec(T[58], (0, 17), [(0, "interrogative"), (1, "suffix-to"), (2, "suffix-nibud"), (4, "suffix-libo"),
                              (5, "universal"), (6, "negative-ne"), (7, "negative-ni")],
             caption=chtml(58, 0, 0), drop=[0], head=[1, 2], foot=[16], rowclass=rc,
             td_cells=unexpected, cell_class={k: "unexpected" for k in unexpected}, th_cols={"interrogative"})
    table_page("7b", "I", "indefinite-negative-pronouns", "Indefinite and Negative Pronouns/Adjectives/Adverbs", s)

    s = Spec(T[59], (0, 6), [(0, "label"), (1, "statement"), (2, "question"), (3, "indirect-question")],
             caption=chtml(59, 0, 0), drop=[0], head=[1], foot=[5],
             rowclass=rows_cls({1: "header", (2, 5): "example"}))
    table_page("7b", "II", "interrogative-particle-li", "Ли – Interrogative Particle", s)


# ------------------------------------------------------------- 8a cards ----
def card_8a():
    s = Spec(T[46], (0, 5), [(0, "tense"), (1, "positive"), (2, "negative")], caption=chtml(46, 0, 0),
             drop=[0], head=[1], rowclass={1: "header", 2: "tense-past", 3: "tense-pres", 4: "tense-fut"})
    table_page("8a", "I", "possession-existence", "Possession/Existence", s)

    s = Spec(T[47], (0, 4), [(0, "complement"), (1, "nuzhen"), (2, "nado")], caption=chtml(47, 0, 0),
             drop=[0], head=[1], rowclass={1: "header", 2: "complement-noun", 3: "complement-verb"})
    table_page("8a", "II", "expressing-need", "Expressing Need", s)

    s = Spec(T[48], (0, 4), [(0, "aspect"), (1, "tense-past"), (2, "tense-pres"), (3, "tense-fut")],
             caption=chtml(48, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", 2: "aspect-impf", 3: "aspect-pf"})
    table_page("8a", "III", "aspect-and-tense", "Aspect and Tense", s)

    s = Spec(T[49], (0, 3), [(0, "pf-prefix"), (1, "impf-infix"), (2, "impf-at-pf-it"), (3, "irregular")],
             caption=chtml(49, 0, 0), drop=[0], head=[1], rowclass={1: "header", 2: "examples"})
    table_page("8a", "IV", "aspectual-pairs", "Aspectual Pairs", s)
    CARD_NOTES["8a"].extend(para_after(49))


# ------------------------------------------------------------- 8b cards ----
def card_8b():
    CARD_NOTES["8b"].append(chtml(54, 0, 1))
    s = Spec(T[55], (0, 7), [(0, "connective russian"), (1, "connective english"), (2, "adversative russian"),
                             (3, "adversative english"), (4, "disjunctive russian"), (5, "disjunctive english")],
             caption=chtml(55, 0, 0), drop=[0], head=[1], foot=[6],
             rowclass=rows_cls({1: "header", (2, 6): "conjunction"}))
    table_page("8b", "I", "coordinating-conjunctions", "Coordinating Conjunctions", s)

    s = Spec(T[56], (0, 25), [(0, "type"), (1, "russian"), (2, "english"), (3, None)], col_end=4,
             caption=chtml(56, 0, 0), drop=[0, 1],
             rowclass=rows_cls({(2, 25): "conjunction"}),
             groups=[(2, 5, "causal"), (5, 15, "temporal"), (15, 18, "conditional"), (18, 19, "object"),
                     (19, 20, "direct-object"), (20, 21, "relative"), (21, 23, "purposive"),
                     (23, 25, "resultative")], th_cols={"type"})
    table_page("8b", "II", "subordinating-conjunctions", "Subordinating Conjunctions", s)

    rc = {21: "notes"}
    for r in range(2, 20, 2):
        rc[r] = "russian"
        rc[r + 1] = "english"
    s = Spec(T[56], (0, 25), [(4, "demonstrative"), (5, "interrogative")], caption=chtml(56, 0, 4),
             drop=[0, 1], foot=[21], rowclass=rc,
             groups=[(2, 4, "thing"), (4, 6, "person"), (6, 8, "quality"), (8, 10, "manner"),
                     (10, 12, "place"), (12, 14, "direction-to"), (14, 16, "direction-from"),
                     (16, 18, "time"), (18, 21, "quantity")])
    table_page("8b", "III", "t-k-correlatives", "Т-К (Complex Sentences)", s)
    CARD_NOTES["8b"].extend(para_after(56))


# ------------------------------------------------------------- 9a cards ----
def card_9a():
    cols = [(0, None), (1, "number")] + [(i + 2, c) for i, c in enumerate(CASE_COLS)]
    s = Spec(T[60], (0, 5), cols, caption=chtml(60, 0, 1), drop=[0], head=[1], foot=[4],
             rowclass={1: "header", 2: "number-sg", 3: "number-pl"})
    table_page("9a", "I", "neuter-mya-nouns", "Neuter Irregular ~мя", s)

    list_page("9a", "II", "neuter-plural-i", "Neuter Nouns with Plural ~и", chtml(61, 0, 0),
              split_commas(cell(61, 1, 0)))

    cols = [(0, "noun"), (1, "number")] + [(i + 2, c) for i, c in enumerate(CASE_COLS)]
    s = Spec(T[62], (0, 16), cols, caption=chtml(62, 0, 0), drop=[0], head=[1], foot=[15],
             rowclass=rows_cls({1: "header", (2, 15): "noun"}))
    table_page("9a", "III", "irregular-declensions", "Irregular Declensions", s)

    list_page("9a", "IV", "masculine-gen-pl-zero", "Masculine Nouns with Gen Pl ~ø", chtml(63, 0, 0),
              split_commas(cell(63, 1, 0)), notes=[chtml(63, 2, 0)])
    list_page("9a", "V", "feminine-ika-nouns", "Feminine ~йка Nouns", chtml(64, 0, 0),
              split_commas(cell(64, 1, 0)))
    items = []
    for g in range(3):
        for r in range(1, 7):
            c = next((x for x in T[65].rows[r] if x.col == g), None)
            if c is None:
                continue
            for p in c.paras:
                h = runs_to_html(p).strip()
                if h:
                    items.append((h, 0))
    list_page("9a", "VI", "miscellaneous-gen-pl", "Miscellaneous Nouns with Irregular Gen Pl", chtml(65, 0, 0), items)


# ------------------------------------------------------------- 9b cards ----
def card_9b():
    list_page("9b", "I", "indeclinable-nouns", "Indeclinable Nouns", chtml(77, 0, 1), split_commas(cell(77, 1, 1)))
    for ti, num, slug, title in [(78, "II", "masculine-locative", "Masculine ‘Locative’ Case"),
                                 (79, "III", "masculine-plural-a", "Masculine Plural in ~а́"),
                                 (80, "IV", "masculine-two-plurals", "Masculine Nouns with 2 Plural Forms"),
                                 (81, "V", "plural-ya", "Masculine and Neuter Nouns with Plural ~́ья")]:
        t = T[ti]
        items, notes = [], []
        for r in range(1, len(t.rows)):
            c = t.rows[r][0]
            txt = c.text()
            if txt.startswith("*"):
                notes.extend(cell_html(c, [i]) for i in range(len(c.paras)) if cell_html(c, [i]))
                continue
            m = re.match(r"((?:soft ending in [^:]+|Gen Plur [^:]+):)\s*", txt)
            if m:
                items.append(("heading", html.escape(m.group(1))))
                h = cell_html(c)
                h = h[h.index(":") + 1:].strip()
                fake = type("C", (), {"paras": [[Run(h)]]})
                for it in split_commas_html(h):
                    items.append(it)
            else:
                items.extend(split_commas(c))
        list_page("9b", num, slug, title, chtml(ti, 0, 0), items, notes)
    t = T[82]
    items = []
    for r in range(1, 5):
        c = t.rows[r][0]
        if c.fill:
            items.append(("heading", cell_html(c)))
        else:
            items.extend(split_commas(c))
    list_page("9b", "VI", "plural-only-nouns", "Nouns with Plural Forms Only", chtml(82, 0, 0), items)


def split_commas_html(h):
    out, depth, cur = [], 0, ""
    for ch in h:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append((cur.strip(), 0))
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append((cur.strip(), 0))
    return out


# ------------------------------------------------------------ 10a cards ----
def card_10a():
    CARD_NOTES["10a"].append("Symbols: Eng: # Russ: №")
    cols = [(0, None), (1, "numeral"), (2, "gender-number")] + [(i + 3, c) for i, c in enumerate(CASE_COLS)] + [(9, None)]
    s = Spec(T[66], (0, 8), cols, caption=chtml(66, 0, 1), drop=[0], head=[1],
             rowclass={1: "header", 2: "numeral-1", 3: "numeral-1-5", 4: "numeral-both", 5: "numeral-2",
                       6: "numeral-3", 7: "numeral-4"}, th_cols={"numeral"})
    table_page("10a", "I", "cardinal-numbers-1-4", "Cardinal Numbers: 1-4", s)

    s = Spec(T[67], (0, 9), [(0, "range"), (1, "numerals"), (2, "case-nom case-acc"),
                             (3, "case-gen case-prep case-dat"), (4, "case-inst")],
             caption=chtml(67, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", 2: "numeral-5-10", 3: "numeral-11-19", 4: "numeral-20-30", 5: "numeral-40",
                       6: "numeral-50-80", 7: "numeral-90-100", 8: "numeral-150"})
    table_page("10a", "II", "cardinal-numbers-5-150", "Cardinal Numbers: 5-150", s)

    s = Spec(T[68], (0, 4), [(0, "numerals"), (1, "case-nom case-acc"), (2, "case-gen"), (3, "case-prep"),
                             (4, "case-dat"), (5, "case-inst")],
             caption=chtml(68, 0, 0), drop=[0], head=[1],
             rowclass={1: "header", 2: "numeral-200-400", 3: "numeral-500-900"})
    table_page("10a", "III", "cardinal-numbers-200-900", "Cardinal Numbers: 200-900", s)

    items = [(chtml(69, r, 0), 0) for r in range(1, 5)]
    list_page("10a", "IV", "numeral-notes", "Numeral Notes", chtml(69, 0, 0), items)

    s = Spec(T[70], (0, 6), [(0, "nom-acc numeral"), (1, "nom-acc adjective"), (2, "nom-acc noun"),
                             (3, "oblique numeral"), (4, "oblique adjective-noun"), (5, None),
                             (6, "oblique case-note")],
             caption=chtml(70, 0, 0), drop=[0], head=[1], foot=[5],
             rowclass={1: "header", 2: "numeral-1", 3: "numeral-2-4", 4: "numeral-5-0"},
             td_cells={(2, 3), (3, 3), (4, 3)})
    table_page("10a", "V", "cardinal-numbers-and-cases", "Cardinal Numbers and Cases", s)


# ------------------------------------------------------------ 10b cards ----
def card_10b():
    cols = [(0, None), (1, "numerals")] + [(i + 2, c) for i, c in enumerate(CASE_COLS)]
    s = Spec(T[71], (0, 6), cols, caption=chtml(71, 0, 1), drop=[0], head=[1], foot=[4, 5],
             rowclass={1: "header", 2: "collective-2-3", 3: "collective-4-7"})
    table_page("10b", "I", "collective-numerals", "Collective Numerals", s)

    items = []
    for g in range(5):
        for r in (1, 2):
            items.append((chtml(72, r, g), 0))
    list_page("10b", "II", "number-nouns", "Number-nouns", chtml(72, 0, 0), items, notes=[chtml(72, 3, 0)])

    cols = []
    for g, name in zip(range(0, 8, 2), ["units", "tens", "hundreds", "thousands"]):
        cols += [(g, f"{name} number"), (g + 1, f"{name} ordinal")]
    s = Spec(T[73], (0, 11), cols, caption=chtml(73, 0, 0), drop=[0], foot=[10],
             rowclass={r: f"digit-{r}" for r in range(1, 10)})
    table_page("10b", "III", "ordinal-numbers", "Ordinal Numbers", s)

    s = Spec(T[74], (0, 7), [(0, "clock-time"), (1, "at"), (2, "expression")], caption=chtml(74, 0, 0),
             drop=[0], head=[1], foot=[6],
             rowclass={1: "header", 2: "hour", 3: "minutes-1-29", 4: "half-hour", 5: "minutes-31-59"},
             th_cols={"clock-time"})
    table_page("10b", "IV", "telling-time", "Telling Time", s)

    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    s = Spec(T[75], (0, 3), [(i, d) for i, d in enumerate(days)], caption=chtml(75, 0, 0), drop=[0],
             head=[1], rowclass={1: "english", 2: "russian"})
    table_page("10b", "V", "days-of-the-week", "Days of the Week", s)

    months = ["jan-jul", "feb-aug", "mar-sep", "apr-oct", "may-nov", "jun-dec"]
    s = Spec(T[76], (0, 6), [(0, "label")] + [(i + 1, m) for i, m in enumerate(months)],
             caption=chtml(76, 0, 0), drop=[0], foot=[5],
             rowclass={1: "english first-half", 2: "russian first-half", 3: "english second-half",
                       4: "russian second-half"}, th_cols={"label"})
    table_page("10b", "VI", "dates", "Dates", s)


# ---------------------------------------------------------- index pages ----
def write_indexes():
    items = []
    for card, name in CARDS:
        secs = SECTIONS[card]
        lis = "\n".join(f'    <li><a href="{f}">{html.escape(t)}</a></li>' for f, t in secs)
        notes = "\n".join(f'<p class="note">{n}</p>' for n in CARD_NOTES[card])
        heading = html.escape(card_label(card))
        body = f"""<h1>{heading}</h1>
<p class="revised">Revised {REVISED}</p>
{notes}
<ul class="sections">
{lis}
</ul>"""
        with open(os.path.join(OUT, card, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(card_label(card), [("../index.html", SITE)], body))
        sub = "\n".join(f'      <li><a href="{card}/{f}">{html.escape(t)}</a></li>' for f, t in secs)
        items.append(f'  <li class="card"><a href="{card}/index.html">{heading}</a>\n    <ul>\n{sub}\n    </ul>\n  </li>')
    body = f"""<h1>{SITE}</h1>
<p>Compact Russian grammar reference cards. Each table is on its own page.</p>
<ul class="cards">
{chr(10).join(items)}
</ul>"""
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page(SITE, [("index.html", SITE)], body, depth=0))





def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in (card_1a, card_1b, card_2a, card_2b, card_3a, card_3b, card_4a, card_4b, card_5a, card_5b,
               card_6a, card_6b, card_7a, card_7b, card_8a, card_8b, card_9a, card_9b, card_10a, card_10b):
        fn()
    write_indexes()
    n = sum(len(v) for v in SECTIONS.values())
    print(f"wrote {n} section pages")
    for w in WARNINGS:
        print("WARN", w)


if __name__ == "__main__":
    main()
