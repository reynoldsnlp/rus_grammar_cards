# Scripts

These scripts generate the HTML grammar cards in `docs/` from
`old/ReynoldsGrammarCards.docx` (2016-01-22). They use only the
Python 3 standard library.

```sh
python3 scripts/convert.py          # write the HTML pages into docs/
python3 scripts/verify.py           # check that no text from the .docx was lost
```

Both scripts take an optional output directory argument; the default is `docs/`.

- `docxgrid.py` reads the Word tables into a grid. It handles merged
  cells, shading, Wingdings arrows, and the inline pictures that stand
  for the shifting-stress mark (rendered as a letter with U+033D
  COMBINING X ABOVE). It also writes every accent as a combining mark on a
  true Cyrillic letter: the `.docx` mostly types stressed vowels as Latin
  precomposed letters (`á é ó ý à è ò ë`), which become Cyrillic letters plus
  U+0301/U+0300 (`ë` becomes `ё`). Genuine Latin text (the 6a/6b `s`/`e`
  stress notation, `café`, etc.) is left alone.
- `render.py` turns a table, or part of one, into an HTML `<table>`
  with classes on every row, column, and cell.
- `convert.py` defines the split and layout of every card section and
  writes the card indexes and the top-level `docs/index.html`.
- `typography.py` modernizes the typography of every page (text only, never
  tags): `. . .` → `…`, `---` → `—`, number ranges and spaced hyphens → en
  dash, `60-M` → `60−M` (minus), the zero-ending `ø` → `∅`, straight and wrong-way quotes → curly
  quotes, the 7a.III phonetic stand-ins `Λ ә I` → IPA `ʌ ə ɪ`, and Latin
  letters that name Russian letters in English text (`use o` → `use о`).
  It also marks Russian text with `lang="ru"`, on whole cells and list items
  where possible and with `<span lang="ru">` inside mixed-language text.
- `verify.py` compares the words in the `.docx` with the words in the
  generated HTML. Expected differences are card labels, dates, and
  headers that were added or repeated.

`docs/style.css` is edited by hand; `convert.py` does not overwrite it.
The class names used in the HTML are documented at the top of that file.
