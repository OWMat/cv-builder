// Name and headings in colour, each heading followed by a thin line.
#import "base.typ": *
#let width = paper-width - 3.6cm
#show: setup.with((x: 1.8cm, y: 1.6cm))

#block(below: 1.9em * air, header(width - if cv.photo { 3.3cm } else { 0cm }, name-size: 2.6em,
  name-fill: accent, picture: photo(2.6cm, radius: 50%)))

#for b in cv.blocks {
  if b.kind == "section" {
    title(b, width, above: 1.5em, below: 0.75em, grid(
      columns: (auto, 1fr),
      column-gutter: 0.8em,
      align: horizon,
      text(size: 1.18em, weight: 600, fill: accent, styled(b.left)),
      line(length: 100%, stroke: hairline),
    ))
  } else if b.kind in ("entry", "role") { row(b, width, right: body => text(fill: soft, body)) }
  else if b.kind == "bullet" { bullet(b, width) }
  else { paragraph(b, width) }
}
