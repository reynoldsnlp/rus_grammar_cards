# rus_grammar_cards

Compact Russian grammar reference cards, published at
<https://reynoldsnlp.github.io/rus_grammar_cards/>.

## The HTML in `docs/` is the master copy

All content changes are made directly in the HTML files in `docs/`, one file
per table or list (for example `docs/2a/ii-endings-1st-conj.html`). The shared
stylesheet is `docs/style.css`; the class names used in the HTML are
documented at the top of that file. GitHub Pages publishes `docs/` from the
`main` branch.

The Word files and PDFs in `old/` are an archive. They are **not** kept in
sync with the HTML and should not be edited.

## Card views (umbrella pages)

Each card also has a *card view*, `docs/<card>/card.html`, that arranges
the card's tables like the printed card. Sections made of several tables
can have a combined page too (for example `docs/2a/ii.html` and
`docs/2a/ii-endings.html`). These umbrella pages contain no content of their
own. They show the individual pages in `<iframe class="embed">` elements, so
a change to a table shows up everywhere automatically.

`docs/embed.js` sizes each iframe to fit its content and adds the class
`embedded` to the embedded page, which `style.css` uses to hide the
breadcrumbs and page margins. Attributes on the iframe pick out parts of the
page: `data-only` (show only these parts of `<main>`), `data-hide` (hide
these), and `data-class` (extra classes, such as `columns` for the
four-column lists on 5a/5b). The layout grid is described in `style.css`
under "umbrella pages".

The iframes only resize over http(s). To preview locally, run
`python3 -m http.server -d docs` and open <http://localhost:8000/>.
Opened straight from disk (`file://`), the iframes keep a fixed height and
scroll.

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
