// Centred name, black rules. The safe choice for a bank, a university or the government.
#import "base.typ": *
#let width = paper-width - 3.2cm
#show: setup.with((x: 1.6cm, y: 1.5cm))

#if cv.photo {
  header(width - 3.4cm, name-size: 2em, separator: [ | ], fill: black, picture: photo(2.8cm, height: 3.4cm))
} else {
  block(spot(cv.name, width, align(center, text(size: 2em, weight: "bold", styled(cv.name.left)))))
  for b in cv.contact {
    block(above: 1.1em, below: 0.65em, spot(b, width, align(center, text(size: 0.92em, styled(b.left)))))
  }
}

#for b in cv.blocks {
  if b.kind == "section" {
    title(b, width, stroke: (bottom: 0.6pt + accent), inset: (bottom: 0.35em),
      text(size: 1.18em, weight: "bold", fill: accent, styled(b.left)))
  } else if b.kind in ("entry", "role") { row(b, width) }
  else if b.kind == "bullet" { bullet(b, width) }
  else { paragraph(b, width) }
}
