// Your name on a band of colour, across the whole page.
#import "base.typ": *
#let width = paper-width - 3.4cm
#show: setup.with((x: 1.7cm, y: 1.5cm))
// White text on a dark colour, dark text on a light one.
#let on-accent = if luma(accent).components().first() > 62% { luma(12%) } else { white }

#block(width: 100%, fill: accent, outset: (x: 1.7cm, top: 1.5cm, bottom: 0.65cm), {
  set text(fill: on-accent)
  header(width - if cv.photo { 3.2cm } else { 0cm }, name-size: 2.4em, fill: on-accent,
    picture: photo(2.6cm, radius: 50%))
})
#v(1.2em)

#for b in cv.blocks {
  if b.kind == "section" {
    title(b, width, above: 1.35em, below: 0.7em, stroke: (bottom: 0.5pt + luma(80%)), inset: (bottom: 0.4em),
      text(size: 1.15em, weight: 600, styled(b.left)))
  } else if b.kind in ("entry", "role") { row(b, width, right: body => text(fill: soft, body)) }
  else if b.kind == "bullet" { bullet(b, width) }
  else { paragraph(b, width) }
}
