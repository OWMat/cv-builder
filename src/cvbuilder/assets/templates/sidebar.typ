// Contact details, skills and other short sections in a tinted column. That column is on the right,
// so software that reads the page from left to right starts with your experience.
#import "base.typ": *
#let side = 5.7cm
#let inset = 0.7cm
#let left = 1.6cm
#let width = paper-width - side - left - inset
#let side-width = side - 2 * inset
#show: setup.with(
  (left: left, right: inset, y: 1.5cm),
  background: place(top + right, rect(width: side, height: 100%, fill: accent.lighten(95%))),
)

#let heading(b, width) = title(b, width, above: 1.45em, below: 0.7em,
  stroke: (bottom: 0.5pt + accent.lighten(60%)), inset: (bottom: 0.4em),
  text(size: 1.15em, weight: 600, fill: accent, styled(b.left)))

#let sections = cv.blocks.fold((), (all, b) => {
  if b.kind == "section" or all.len() == 0 { all + ((b,),) }
  else { all.slice(0, -1) + ((..all.last(), b),) }
})
// Without employers, roles or schools a section is short, except the first: that is the profile.
#let is-short(blocks) = blocks.all(b => b.kind not in ("entry", "role"))
#let main = sections.enumerate().filter(((n, blocks)) => n == 0 or not is-short(blocks)).map(x => x.at(1))
#let short = sections.enumerate().filter(((n, blocks)) => n > 0 and is-short(blocks)).map(x => x.at(1))

#grid(
  columns: (1fr, side-width),
  column-gutter: 2 * inset,
  {
    block(below: 1.9em, spot(cv.name, width, text(size: 2.5em, weight: 600, fill: accent, styled(cv.name.left))))
    for b in main.flatten() {
      if b.kind == "section" { heading(b, width) }
      else if b.kind in ("entry", "role") { row(b, width, right: body => text(fill: soft, body)) }
      else if b.kind == "bullet" { bullet(b, width) }
      else { paragraph(b, width) }
    }
  },
  {
    if cv.photo { block(below: 1.2em, photo(2.9cm, radius: 50%)) }
    for b in cv.contact {
      block(above: 0.4em, below: 0.9em, spot(b, side-width, stack(spacing: 0.65em, ..b.parts.map(part => text(size: 0.95em, styled(part))))))
    }
    for b in short.flatten() {
      if b.kind == "section" { heading(b, side-width) }
      else if b.kind == "bullet" { bullet(b, side-width) }
      else { paragraph(b, side-width) }
    }
  },
)
