"""Generic table renderer: Word grid region -> semantic HTML table."""
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docxgrid import runs_to_html  # noqa: E402

HEADER_FILL = "E6E6E6"
WARNINGS = []


def warn(msg):
    WARNINGS.append(msg)


def cell_html(cell, paras=None):
    ps = cell.paras if paras is None else [cell.paras[i] for i in paras]
    parts = [runs_to_html(p).strip() for p in ps]
    # drop leading/trailing empty paragraphs, keep interior blank lines
    while parts and not parts[0]:
        parts.pop(0)
    while parts and not parts[-1]:
        parts.pop()
    return "<br>".join(parts)


def attrs(**kw):
    out = []
    for k, v in kw.items():
        if v in (None, "", 1) and k in ("colspan", "rowspan"):
            continue
        if v in (None, ""):
            continue
        out.append(f' {k.rstrip("_")}="{html.escape(str(v))}"')
    return "".join(out)


class Spec:
    """Describe how to carve one HTML table out of a Word table.

    cols: list of (grid_start, class or None) from left to right; None drops.
    The last column extends to grid col `col_end`.
    """

    def __init__(self, table, rows, cols, col_end=None, caption=None, head=(),
                 foot=(), foot_mode="merge", drop=(), rowclass=None, groups=(),
                 th_cols=(), fill_class=None, cell_class=None, td_cells=(),
                 th_cells=(), notes_after=(), drop_empty_rows=True, header_fill=True, intro=()):
        self.t = table
        self.rows = list(range(*rows))
        self.cols = cols
        self.col_end = col_end if col_end is not None else table.ncols
        self.caption = caption
        self.head = set(head)
        self.foot = list(foot)
        self.foot_mode = foot_mode
        self.drop = set(drop)
        self.rowclass = rowclass or {}
        self.groups = list(groups)
        self.th_cols = set(th_cols)
        self.fill_class = fill_class or {}
        self.cell_class = cell_class or {}
        self.td_cells = set(td_cells)
        self.th_cells = set(th_cells)
        self.notes_after = list(notes_after)
        self.drop_empty_rows = drop_empty_rows
        self.header_fill = header_fill
        self.intro = list(intro)
        self.foot_html = []


def logical_columns(spec):
    """Return list of (cls, x0, x1) in twips for kept and dropped columns."""
    t = spec.t
    out = []
    for i, (g, cls) in enumerate(spec.cols):
        g2 = spec.cols[i + 1][0] if i + 1 < len(spec.cols) else spec.col_end
        out.append((cls, t.edges[g], t.edges[g2]))
    return out


def map_cell(spec, lcols, cell):
    """Logical column indexes a cell covers (by column centers)."""
    t = spec.t
    x0, x1 = t.edges[cell.col], t.edges[cell.end]
    lo, hi = t.edges[spec.cols[0][0]], t.edges[spec.col_end]
    if x1 <= lo or x0 >= hi:
        return []
    hit = [i for i, (_, a, b) in enumerate(lcols) if x0 <= (a + b) / 2 < x1]
    if not hit:
        mid = (x0 + x1) / 2
        hit = [i for i, (_, a, b) in enumerate(lcols) if a <= mid < b]
    return hit


def build_grid(spec):
    """Map kept rows to lists of placed cells: (lcol_start, lcol_span, rowspan, cell)."""
    lcols = logical_columns(spec)
    kept_rows = [r for r in spec.rows if r not in spec.drop]
    placed = {}
    for r in kept_rows:
        row = []
        for c in spec.t.rows[r]:
            hit = map_cell(spec, lcols, c)
            hit = [i for i in hit if lcols[i][0] is not None]
            if not hit:
                continue
            if hit != list(range(hit[0], hit[-1] + 1)) and r not in spec.foot:
                warn(f"T{spec.t.index} r{r}: non-contiguous mapping for {c}")
            # rowspan counted over kept rows only
            span_rows = [x for x in range(r, r + c.rowspan) if x in kept_rows]
            row.append([hit[0], len(hit), span_rows, c])
        placed[r] = row
    # optionally drop rows with no content-bearing cells of their own
    if spec.drop_empty_rows:
        for r in list(kept_rows):
            if not placed[r] or all(not pc[3].text() for pc in placed[r]):
                kept_rows.remove(r)
                del placed[r]
        for r in kept_rows:
            for pc in placed[r]:
                pc[2] = [x for x in pc[2] if x in kept_rows]
    return lcols, kept_rows, placed


def render_table(spec, table_id, table_class):
    lcols, kept_rows, placed = build_grid(spec)
    keep_idx = [i for i, (cls, _, _) in enumerate(lcols) if cls is not None]
    pos = {i: n for n, i in enumerate(keep_idx)}
    ncols = len(keep_idx)

    foot_rows = [r for r in kept_rows if r in spec.foot]
    body_rows = [r for r in kept_rows if r not in spec.foot]
    head_rows = [r for r in body_rows if r in spec.head]
    body_rows = [r for r in body_rows if r not in spec.head]

    occupied = {}  # (row, kept col) -> True for rowspans

    def render_row(r, section):
        cells_out = []
        cols_here = set()
        for start, span, rows_span, c in sorted(placed[r], key=lambda x: x[0]):
            classes = [lcols[i][0] for i in range(start, start + span)]
            classes = list(dict.fromkeys(" ".join(classes).split()))
            if c.fill and c.fill in spec.fill_class:
                classes.append(spec.fill_class[c.fill])
            extra = spec.cell_class.get((r, c.col))
            if extra:
                classes.extend(extra.split())
            is_th = False
            if (r, c.col) in spec.th_cells:
                is_th = True
            elif (r, c.col) in spec.td_cells:
                is_th = False
            elif section == "thead":
                is_th = True
            elif section == "tbody":
                if c.fill == HEADER_FILL and spec.header_fill and c.fill not in spec.fill_class:
                    is_th = True
                if lcols[start][0] in spec.th_cols:
                    is_th = True
            content = cell_html(c)
            tag = "th" if is_th else "td"
            scope = None
            if is_th:
                if section == "thead":
                    scope = "colgroup" if span > 1 else "col"
                else:
                    scope = "rowgroup" if len(rows_span) > 1 else "row"
            for rr in rows_span:
                for k in range(start, start + span):
                    if (rr, k) in occupied:
                        warn(f"T{spec.t.index} r{rr}: column {k} filled twice")
                    occupied[(rr, k)] = True
            cols_here.update(range(start, start + span))
            cells_out.append(
                (pos[start], f"<{tag}{attrs(class_=' '.join(classes), colspan=span, rowspan=len(rows_span), scope=scope)}>{content}</{tag}>")
            )
        # fill holes so every row is rectangular
        for k in keep_idx:
            if (r, k) not in occupied:
                occupied[(r, k)] = True
                cells_out.append((pos[k], f"<td{attrs(class_=lcols[k][0])}></td>"))
        cells_out.sort(key=lambda x: x[0])
        rc = spec.rowclass.get(r)
        if rc is None:
            warn(f"T{spec.t.index} r{r}: no row class")
        return f"    <tr{attrs(class_=rc)}>" + "".join(x[1] for x in cells_out) + "</tr>"

    out = []
    if spec.caption is not None:
        out.append(f'<h1 id="{table_id}-title">{spec.caption}</h1>')
    out.extend(f'<p class="intro">{x}</p>' for x in spec.intro)
    label = f' aria-labelledby="{table_id}-title"' if spec.caption is not None else ""
    out.append(f'<table id="{table_id}" class="{table_class}"{label}>')
    out.append("  <colgroup>" + "".join(f'<col class="{lcols[i][0]}">' for i in keep_idx) + "</colgroup>")
    if head_rows:
        out.append("  <thead>")
        out.extend(render_row(r, "thead") for r in head_rows)
        out.append("  </thead>")
    if spec.groups:
        grouped = set()
        for g0, g1, gcls in spec.groups:
            rows = [r for r in body_rows if g0 <= r < g1]
            if not rows:
                continue
            grouped.update(rows)
            out.append(f'  <tbody class="{gcls}">')
            out.extend(render_row(r, "tbody") for r in rows)
            out.append("  </tbody>")
        rest = [r for r in body_rows if r not in grouped]
        if rest:
            warn(f"T{spec.t.index}: rows {rest} outside any group")
            out.append("  <tbody>")
            out.extend(render_row(r, "tbody") for r in rest)
            out.append("  </tbody>")
    else:
        out.append("  <tbody>")
        out.extend(render_row(r, "tbody") for r in body_rows)
        out.append("  </tbody>")
    footnotes = []
    if foot_rows and spec.foot_mode == "row":
        out.append("  <tfoot>")
        out.extend(render_row(r, "tfoot") for r in foot_rows)
        out.append("  </tfoot>")
    elif foot_rows:
        for r in foot_rows:
            content = "<br>".join(
                x for x in (cell_html(c) for c in spec.t.rows[r]
                            if map_cell(spec, lcols, c) and any(lcols[i][0] for i in map_cell(spec, lcols, c)))
                if x)
            footnotes.append(content)
    footnotes.extend(spec.foot_html)
    out.append("</table>")
    if footnotes:
        out.append('<div class="footnotes">' + "".join(f"<p>{x}</p>" for x in footnotes) + "</div>")
    for (r, g) in spec.notes_after:
        c = next(x for x in spec.t.rows[r] if x.col == g)
        out.append(f'<p class="note">{cell_html(c)}</p>')
    return "\n".join(out)
