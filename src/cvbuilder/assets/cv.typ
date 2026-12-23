// Single-column A4 CV that recruitment software can read. The content arrives as JSON from Python.
#let cv = json(bytes(sys.inputs.data))

#set document(title: cv.name + " - CV", author: cv.name)
#set page(paper: "a4", margin: (x: 1.6cm, y: 1.5cm))
#set text(font: "Libertinus Serif", size: float(sys.inputs.size) * 1pt, hyphenate: false)
#set par(leading: 0.55em, spacing: 0.7em)
#set list(indent: 0.3em, body-indent: 0.5em)

#let styled(spans) = spans.map(s => {
  let body = [#s.text]
  if s.bold { body = strong(body) }
  if s.italic { body = emph(body) }
  if s.url != none { body = link(s.url, underline(offset: 2pt, stroke: 0.4pt, body)) }
  body
}).join()

// A heading with something on the right, such as a date.
#let row(b, above: 0.95em) = block(above: above, below: 0.65em, sticky: true, grid(
  columns: (1fr, auto),
  column-gutter: 1em,
  styled(b.left), styled(b.right),
))

#let render = (
  name: b => align(center, text(size: 2em, weight: "bold", styled(b.left))),
  contact: b => align(center, text(size: 0.92em, styled(b.left))),
  section: b => block(
    above: 1.25em,
    below: 0.75em,
    width: 100%,
    sticky: true,
    stroke: (bottom: 0.6pt),
    inset: (bottom: 0.35em),
    text(size: 1.18em, weight: "bold", styled(b.left)),
  ),
  entry: b => row(b),
  role: b => row(b),
  bullet: b => block(above: 0.62em, below: 0.62em, list(styled(b.left))),
  text: b => block(above: 0.65em, below: 0.65em, styled(b.left)),
)

#let in-header = true
#for b in cv.blocks {
  if b.kind == "section" { in-header = false }
  let kind = if in-header and b.kind == "text" { "contact" } else { b.kind }
  (render.at(kind))(b)
}
