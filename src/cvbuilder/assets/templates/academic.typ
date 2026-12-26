// The look of a scientific article: small capitals, thin rules and the letters of LaTeX.
#import "base.typ": *
#let width = paper-width - 4cm
#show: setup.with((x: 2cm, y: 1.8cm))

#if cv.photo {
  header(width - 3.1cm, name-size: 2.1em, picture: photo(2.5cm, height: 3.1cm))
} else {
  block(spot(cv.name, width, align(center, text(size: 2.1em, styled(cv.name.left)))))
  for b in cv.contact {
    block(above: 1em, below: 0.4em, spot(b, width, align(center, text(size: 0.92em, contact(b, [ #sym.diamond.small ])))))
  }
}

#for b in cv.blocks {
  if b.kind == "section" {
    title(b, width, above: 1.45em, below: 0.7em, stroke: (bottom: 0.4pt + accent), inset: (bottom: 0.35em),
      text(size: 1.2em, fill: accent, smallcaps(styled(b.left))))
  } else if b.kind in ("entry", "role") { row(b, width, right: body => emph(body)) }
  else if b.kind == "bullet" { bullet(b, width) }
  else { paragraph(b, width) }
}
