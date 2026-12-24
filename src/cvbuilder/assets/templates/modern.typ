// Large name on the left, coloured headings, quiet dates.
#import "base.typ": *
#let width = paper-width - 3.6cm
#show: setup.with((x: 1.8cm, y: 1.6cm))

#header(width - if cv.photo { 3.2cm } else { 0cm }, name-size: 2.5em, picture: photo(2.7cm, radius: 0.35cm))
#v(0.5em)

#for b in cv.blocks {
  if b.kind == "section" {
    title(b, width, above: 1.5em, below: 0.7em, text(size: 1.2em, weight: 600, fill: accent, styled(b.left)))
  } else if b.kind in ("entry", "role") { row(b, width, right: body => text(fill: soft, body)) }
  else if b.kind == "bullet" { bullet(b, width) }
  else { paragraph(b, width) }
}
