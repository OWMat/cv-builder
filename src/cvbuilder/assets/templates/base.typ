// What every template shares. The CV arrives as JSON from Python, already split in a header, with
// the name and contact details, and sections. Nothing is added to the text: recruitment software
// has to find in the PDF exactly what is in the CV.
#let cv = json(bytes(sys.inputs.data))
#let accent = rgb(cv.color)
#let soft = luma(35%)
#let air = cv.air // how far lines are apart: more than 1 when a short CV leaves room
#let paper-width = 21cm

#let setup(margin, body, ..page-options) = {
  set document(title: cv.title, author: cv.name.text)
  set page(paper: "a4", margin: margin, ..page-options)
  set text(font: cv.font, size: cv.size * 1pt, hyphenate: false)
  set par(leading: 0.55em * calc.min(air, 1.2), spacing: 0.7em * air)
  set list(indent: 0.15em, body-indent: 0.6em, marker: text(fill: luma(45%), sym.bullet))
  body
}

#let styled(spans) = spans.map(s => {
  let body = [#s.text]
  if s.bold { body = strong(body) }
  if s.italic { body = emph(body) }
  if s.url != none { body = link(s.url, underline(offset: 2pt, stroke: 0.4pt, body)) }
  body
}).join()

// Tells Python where a line of the CV is on the page, so you can click on it in the studio.
#let point(b, width) = context {
  let at = here().position()
  [#metadata((line: b.index, page: at.page, x: at.x / 1pt, y: at.y / 1pt, width: width / 1pt))<place>]
}
#let spot(b, width, body) = {
  point(b, width)
  block(above: 0pt, below: 0pt, width: 100%, body)
  point(b, width)
}

// The parts of a contact line, which are separated by "|" in the CV.
#let contact(b, separator) = b.parts.map(styled).join(separator)

// Nothing at all when the CV has no photo.
#let photo(width, height: auto, radius: 0pt) = if cv.photo { box(
  width: width,
  height: if height == auto { width } else { height },
  radius: radius,
  clip: true,
  image("photo.svg", width: 100%, height: 100%, fit: "cover"),
) }

// An employer or school is a bit larger than the roles below it, so you see where one starts.
#let sized(b, body) = if b.kind == "entry" { text(size: 1.07em, body) } else { body }
#let hairline = 0.5pt + luma(80%)

// A heading with something on the right, such as a date.
#let row(b, width, above: 0.95em, right: body => body) = block(
  above: above * air,
  below: 0.65em * air,
  sticky: true,
  spot(b, width, grid(
    columns: (1fr, auto),
    column-gutter: 1em,
    align: bottom,
    sized(b, styled(b.left)), right(styled(b.right)),
  )),
)
#let bullet(b, width) = block(above: 0.62em * air, below: 0.62em * air, spot(b, width, list(styled(b.left))))
#let paragraph(b, width) = block(above: 0.65em * air, below: 0.65em * air, spot(b, width, styled(b.left)))
#let title(b, width, above: 1.25em, below: 0.75em, ..options, body) = block(
  above: above * air,
  below: below * air,
  width: 100%,
  sticky: true,
  spot(b, width, block(width: 100%, ..options, body)),
)

// The name and contact details above each other, with the photo next to them.
#let header(width, name-size: 2.2em, name-fill: auto, separator: [ #sym.dot.c ], fill: soft, picture: none) = grid(
  columns: (1fr, auto),
  column-gutter: 1.2em,
  align: horizon,
  {
    spot(cv.name, width, {
      set text(fill: name-fill) if name-fill != auto
      text(size: name-size, weight: 600, styled(cv.name.left))
    })
    for b in cv.contact {
      block(above: 1em, below: 0pt, spot(b, width, text(fill: fill, contact(b, separator))))
    }
  },
  picture,
)
