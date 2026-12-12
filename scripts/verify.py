"""Compare word multisets between the docx and the generated HTML."""
import collections
import os
import glob
import html
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docxgrid import load_body, paragraph_runs, W  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "docs")
body = load_body(os.path.join(REPO, "old", "ReynoldsGrammarCards.docx"))


# Characters that typography.py deliberately replaces (7a.III phonetics).
SAME = str.maketrans({"ә": "ə", "Λ": "ʌ", "ɪ": "I", "ø": "∅"})


def norm_words(text):
    text = unicodedata.normalize("NFC", text).translate(SAME)
    return re.findall(r"[\ẁ-ͯ]+", text.lower())


src = collections.Counter()
for p in body.iter(W + "p"):
    src.update(norm_words("".join(r.text for r in paragraph_runs(p))))

out = collections.Counter()
for f in glob.glob(DOCS + "/**/*.html", recursive=True):
    if f.endswith("index.html"):
        continue
    s = open(f, encoding="utf-8").read()
    s = re.sub(r"<title>.*?</title>|<nav.*?</nav>", " ", s, flags=re.S)
    s = re.sub(r"</?(b|i|u|sup|span)\b[^>]*>", "", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    out.update(norm_words(s))
# card index notes count too
for f in glob.glob(DOCS + "/*/index.html"):
    s = open(f, encoding="utf-8").read()
    notes = re.findall(r'<p class="note"[^>]*>(.*?)</p>', s, flags=re.S)
    notes = re.sub(r"</?(b|i|u|sup|span)\b[^>]*>", "", " ".join(notes))
    out.update(norm_words(html.unescape(re.sub(r"<[^>]+>", " ", notes))))

missing = src - out
extra = out - src
print("source words:", sum(src.values()), " output words:", sum(out.values()))
print("MISSING (in docx, not in HTML):", sum(missing.values()))
print(sorted(missing.items(), key=lambda x: -x[1])[:80])
print("EXTRA (in HTML, not in docx):", sum(extra.values()))
print(sorted(extra.items(), key=lambda x: -x[1])[:80])
