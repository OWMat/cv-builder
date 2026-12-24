// Dates and places in the margin, so a reader can follow your career along one line.
#import "base.typ": *
#let margin = 3.6cm
#let gutter = 0.5cm
#let full = paper-width - 3.4cm
#let width = full - margin - gutter
#show: setup.with((x: 1.7cm, y: 1.6cm))
#let indent(body) = pad(left: margin + gutter, body)

#grid(
  columns: (margin, 1fr),
  column-gutter: gutter,
  align: horizon,
  photo(2.6cm, radius: 50%),
  header(width, name-size: 2.4em),
)
#v(0.4em)

#for b in cv.blocks {
  if b.kind == "section" {
    title(b, full, above: 1.35em, stroke: (top: 0.6pt + accent), inset: (top: 0.5em),
      text(size: 1.12em, weight: 600, fill: accent, styled(b.left)))
  } else if b.kind in ("entry", "role") {
    block(above: 0.95em * air, below: 0.65em * air, sticky: true, spot(b, full, grid(
      columns: (margin, 1fr),
      column-gutter: gutter,
      text(size: 0.9em, fill: soft, styled(b.right)), styled(b.left),
    )))
  } else if b.kind == "bullet" { indent(bullet(b, width)) }
  else { indent(paragraph(b, width)) }
}
