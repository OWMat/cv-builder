// Contact details, skills and other short sections in a tinted column. That column is on the right,
// so software that reads the page from left to right starts with your experience.
#import "base.typ": *
#let side = 6.1cm
#let inset = 0.75cm
#let left = 1.5cm
#let width = paper-width - side - left - inset
#let side-width = side - 2 * inset
#show: setup.with(
  (left: left, right: inset, y: 1.5cm),
  background: place(top + right, rect(width: side, height: 100%, fill: accent.lighten(91%))),
)

#let heading(b, width) = title(b, width, above: 1.45em, below: 0.7em,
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
    block(below: 1.9em, spot(cv.name, width, text(size: 2.4em, weight: 600, styled(cv.name.left))))
    for b in main.flatten() {
      if b.kind == "section" { heading(b, width) }
      else if b.kind in ("entry", "role") { row(b, width, right: body => text(fill: soft, body)) }
      else if b.kind == "bullet" { bullet(b, width) }
      else { paragraph(b, width) }
    }
  },
  {
    if cv.photo { block(below: 1.2em, photo(side-width, radius: 0.25cm)) }
    for b in cv.contact {
      block(above: 0.4em, below: 0.65em, spot(b, side-width, stack(spacing: 0.65em, ..b.parts.map(styled))))
    }
    for b in short.flatten() {
      if b.kind == "section" { heading(b, side-width) }
      else if b.kind == "bullet" { bullet(b, side-width) }
      else { paragraph(b, side-width) }
    }
  },
)
