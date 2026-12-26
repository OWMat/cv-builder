// A very large name and heavy headings with a block of colour. For a job where you may stand out.
#import "base.typ": *
#let width = paper-width - 3.4cm
#show: setup.with((x: 1.7cm, y: 1.5cm))

#block(below: 1.7em * air, {
  grid(columns: (1fr, auto), column-gutter: 1.2em, align: horizon,
    {
      spot(cv.name, width - if cv.photo { 3.6cm } else { 0cm },
        text(size: 3.7em, weight: 600, tracking: -0.03em, fill: accent, styled(cv.name.left)))
      for b in cv.contact {
        block(above: 1.3em, below: 0pt, spot(b, width - if cv.photo { 3.6cm } else { 0cm }, contact(b, h(1.3em))))
      }
    },
    photo(3cm, radius: 6pt))
})

#for b in cv.blocks {
  if b.kind == "section" {
    title(b, width, above: 1.6em, below: 0.8em, grid(columns: (auto, 1fr), column-gutter: 0.55em, align: horizon,
      rect(width: 0.75em, height: 0.75em, fill: accent), text(size: 1.4em, weight: 600, styled(b.left))))
  } else if b.kind in ("entry", "role") {
    row(b, width, right: body => text(weight: 600, size: 0.94em, fill: accent, body))
  } else if b.kind == "bullet" { bullet(b, width) }
  else { paragraph(b, width) }
}
