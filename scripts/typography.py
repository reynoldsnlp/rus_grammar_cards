"""Modern typography for the generated HTML.

The cards were typed before Unicode fonts were the norm, so the .docx uses
ASCII and look-alike stand-ins for several characters. These functions fix
them in the HTML output only (the .docx is left untouched). Only text is
changed, never tags or attribute values.
"""
import re

TAG = re.compile(r"(<[^>]+>)")
VOID = {"br", "col", "hr", "img", "input", "link", "meta", "wbr"}
INLINE = {"a", "abbr", "b", "em", "i", "span", "strong", "sub", "sup", "u"}

# Phonetic symbols on 7a.III: the cards used look-alikes for IPA letters.
IPA = {
    "Λ": "ʌ",  # GREEK CAPITAL LAMDA -> LATIN SMALL LETTER TURNED V (cup)
    "ә": "ə",  # CYRILLIC SMALL LETTER SCHWA -> LATIN SMALL LETTER SCHWA
}
IPA_I = re.compile(r"(?<![A-Za-z.])I(?![A-Za-z.])")  # [I] (bit) -> [ɪ]; not "7a.I"

# Latin letters standing in for Cyrillic ones where English text names a
# Russian letter or ending. Each pattern is specific to one context so that
# genuine Latin (o'clock, w/o, the 6a "s/e" notation, transliterations,
# outline references like 1b.III.c) is never touched.
LOOKALIKES = [
    (r"из\(o\)", "из(о)"),                                  # 5a, 5b
    (r"\bo / ё", "о / ё"),                                   # 1a.II
    (r"(use |becomes a )(['‘])e(['’])", r"\1\2е\3"),         # 1a.II
    (r"~o(?= ending)", "~о"),                                 # 1a.II
    (r"(spelled|Add) ~e\b", r"\1 ~е"),                       # 1a.II, 4a.I
    (r"The \(o\) is used", "The (о) is used"),               # 3b.III
    (r"pronounced e, not ё", "pronounced е, not ё"),          # 7a.III
    (r"Use o if", "Use о if"),                                # 7a.VI
    (r"otherwise use e\b", "otherwise use е"),               # 7a.VI
]

OPEN = r"\s(\[=:–—"  # a quote after one of these is an opening quote

# One-character replacements. They are decided on a page's running text,
# so a rule can see across inline tags (e.g. <b>то -</b> <i>that</i>).
CHAR_RULES = [
    (re.compile(r"(?<![\d-])\d+(-)\d+(?![\d-])"), "–"),        # 1-4 -> 1–4 (not 2016-01-22)
    (re.compile(r"(?<=\s)-(?=\s)"), "–"),                      # a - b -> a – b
    (re.compile(r"(?<=\d)-(?=[A-Z]\b)"), "\u2212"),             # 60-M -> 60−M (minus)
    (re.compile("\u00f8"), "\u2205"),                            # ø -> ∅ (zero ending)
    (re.compile(r"(?<=\w)'(?=\w)"), "’"),                      # o'clock, Q's
    (re.compile(r"(?<=\d)'(?=s)"), "’"),                       # 1000's
    (re.compile(rf"(?<=[{OPEN}])'"), "‘"),                     # opening single
    (re.compile(r"'"), "’"),                                   # any other single
    (re.compile(rf"(?<=[{OPEN}])”"), "“"),                     # wrong-way opening double
]


def fix_node(s):
    """Multi-character fixes, applied within one text node."""
    s = re.sub(r"\.(?:\s?\.){2}", "…", s)  # . . .  ...  -> …
    s = re.sub(r"(?<!-)---(?!-)", "—", s)  # --- (not applicable) -> —
    s = re.sub(r"(?<=\s)-'", "– '", s)     # " -'to fly'" -> " – ‘to fly’"
    for a, b in LOOKALIKES:
        s = re.sub(a, b, s)
    return s


def fix_chars(text, ipa=False):
    """Return {index: new_char} for the one-character rules.

    A rule replaces the character matched by its first group, if it has
    one, else the (single) character it matched.
    """
    rules = list(CHAR_RULES)
    if ipa:
        rules += [(re.compile(re.escape(a)), b) for a, b in IPA.items()]
        rules.append((IPA_I, "ɪ"))
    work, changes = list(text), {}
    for rx, rep in rules:
        for m in rx.finditer("".join(work)):
            k = m.start(1) if rx.groups else m.start()
            if k not in changes:
                changes[k] = work[k] = rep
    return changes


def fix_text(s, ipa=False):
    """All fixes for a standalone string (page titles, breadcrumbs)."""
    s = fix_node(s)
    ch = fix_chars("\n" + s, ipa)
    return "".join(ch.get(i + 1, c) for i, c in enumerate(s))


def _fix_html(html, ipa=False):
    parts = TAG.split(html)
    for i in range(0, len(parts), 2):
        parts[i] = fix_node(parts[i])
    # Running text: inline tags are transparent, other tags are breaks.
    text, where = [], []
    for i, part in enumerate(parts):
        if i % 2:
            m = re.match(r"</?([a-zA-Z0-9]+)", part)
            if not (m and m.group(1).lower() in INLINE):
                text.append("\n")
                where.append(None)
        else:
            for j, c in enumerate(part):
                text.append(c)
                where.append((i, j))
    for k, rep in fix_chars("".join(text), ipa).items():
        if where[k]:
            i, j = where[k]
            parts[i] = parts[i][:j] + rep + parts[i][j + 1:]
    return "".join(parts)


# Russian text gets lang="ru" (WCAG 3.1.2, "Language of Parts"), so screen
# readers pronounce it as Russian and browsers apply Russian hyphenation and
# font features.
CYR = "Ѐ-ӿ"
MARKS = "̀-ͯ"
RUN = re.compile(
    rf"~?[{CYR}](?:[{CYR}{MARKS}~  /\-,.;:!?()«»—–…]*[{CYR}{MARKS}])?")
LATIN = re.compile(r"[A-Za-z]")


def _mark_elements(html):
    """Add lang="ru" to cells, list items, etc. whose text is all Russian."""
    def repl(m):
        tag, attrs, inner = m.group(1), m.group(2) or "", m.group(3)
        if "lang=" in attrs or (tag == "li" and "<li" in inner):
            return m.group(0)
        text = re.sub(r"<[^>]+>", "", inner)
        if re.search(f"[{CYR}]", text) and not LATIN.search(text):
            return f'<{tag}{attrs} lang="ru">{inner}</{tag}>'
        return m.group(0)
    return re.sub(r"<(td|th|li|p|h1|dd|dt)(\s[^>]*)?>(.*?)</\1>", repl, html, flags=re.S)


def _wrap_runs(html):
    """Wrap Russian runs inside mixed-language elements in <span lang="ru">."""
    out, stack = [], []
    for i, part in enumerate(TAG.split(html)):
        if i % 2:
            m = re.match(r"<(/?)([a-zA-Z0-9]+)", part)
            if m and m.group(2).lower() not in VOID and not part.endswith("/>"):
                if m.group(1):
                    if stack:
                        stack.pop()
                else:
                    stack.append('lang="ru"' in part)
            out.append(part)
        elif any(stack) or not part.strip():
            out.append(part)
        else:
            out.append(RUN.sub(lambda m: f'<span lang="ru">{m.group(0)}</span>', part))
    return "".join(out)


def polish(html, ipa=False):
    """Fix typography, then mark Russian text with lang="ru"."""
    return _wrap_runs(_mark_elements(_fix_html(html, ipa)))
