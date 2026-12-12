# rus_grammar_cards

Compact Russian grammar reference cards, published at
<https://reynoldsnlp.github.io/rus_grammar_cards/>.

## The HTML in `docs/` is the master copy

All content changes are made directly in the HTML files in `docs/`, one file
per table or list (for example `docs/2a/ii-endings.html`). The shared
stylesheet is `docs/style.css`; the class names used in the HTML are
documented at the top of that file. GitHub Pages publishes `docs/` from the
`main` branch.

The Word files and PDFs in `old/` are an archive. They are **not** kept in
sync with the HTML and should not be edited.

## Using the old PDFs for display issues

The HTML was converted from `old/ReynoldsGrammarCards.docx` (2016-01-22).
Some visual details didn't come through the conversion cleanly, such as
table layouts, line breaks, and symbols that Word drew as pictures. When
fixing these, compare against the PDFs in `old/`:

- `old/ReynoldsGrammarCards_2013-07-15.pdf` is the newest PDF of the complete
  card set.
- The `old/ReynoldsGrammarCards_2016-01-22*.pdf` files match the `.docx`
  but cover only part of the cards.

Use the PDFs only for how things should look. For wording, the HTML wins:
it includes revisions made after 2013, plus corrections made since the
conversion.

## Repository layout

| Path | Contents |
|---|---|
| `docs/` | The grammar cards as HTML (master copy) |
| `old/` | Archived Word files and PDFs (see `old/README.md`) |
| `scripts/` | The one-time `.docx` → HTML conversion (see `scripts/README.md`) |
