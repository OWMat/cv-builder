// A dark column on the left with your photo, contact details, skills and languages. In the file it comes
// after your experience, so software that follows the order of the file starts with your work.
#import "base.typ": *
#let side = 6cm
#let inset = 0.75cm
#let right = 1.5cm
#let width = paper-width - side - right - inset
#let side-width = side - 2 * inset
#let top = 1.5cm
// The text in the column has to be readable on every colour.
#let is-light = luma(accent).components().first() > 62%
#let on-accent = if is-light { luma(12%) } else { white }
#let heading-color = if is-light { black } else { accent }
#show: setup.with(
  (left: inset, right: right, y: top),
  background: place(left + std.top, rect(width: side, height: 100%, fill: accent)),
)

#let sections = cv.blocks.fold((), (all, b) => {
  if b.kind == "section" or all.len() == 0 { all + ((b,),) }
  else { all.slice(0, -1) + ((..all.last(), b),) }
})
// Without employers, roles or schools a section is short, except the first: that is the profile.
#let is-short(blocks) = blocks.all(b => b.kind not in ("entry", "role"))
#let main = sections.enumerate().filter(((n, blocks)) => n == 0 or not is-short(blocks)).map(x => x.at(1))
#let short = sections.enumerate().filter(((n, blocks)) => n > 0 and is-short(blocks)).map(x => x.at(1))

#let beside = {
  set text(fill: on-accent)
  set list(marker: text(fill: on-accent, sym.bullet))
  if cv.photo { block(below: 1.4em, photo(3.2cm, radius: 50%)) }
  for b in cv.contact {
    block(above: 0.4em, below: 0.9em, spot(b, side-width,
      stack(spacing: 0.7em, ..b.parts.map(part => text(size: 0.95em, styled(part))))))
  }
  for b in short.flatten() {
    if b.kind == "section" {
      title(b, side-width, above: 1.7em, below: 0.7em, stroke: (bottom: 0.5pt + on-accent.transparentize(55%)),
        inset: (bottom: 0.4em), text(size: 1.12em, weight: 600, styled(b.left)))
    } else if b.kind == "bullet" { bullet(b, side-width) }
    else { paragraph(b, side-width) }
  }
}

// Written from right to left, the wide column is the first one, also in the file.
#set text(dir: rtl)
#grid(
  columns: (1fr, side-width),
  column-gutter: 2 * inset,
  {
    set text(dir: ltr)
    block(below: 1.7em * air, spot(cv.name, width, text(size: 2.6em, weight: 600, fill: heading-color, styled(cv.name.left))))
    for b in main.flatten() {
      if b.kind == "section" {
        title(b, width, above: 1.45em, below: 0.7em, text(size: 1.22em, weight: 600, fill: heading-color, styled(b.left)))
      } else if b.kind in ("entry", "role") { row(b, width, right: body => text(fill: soft, body)) }
      else if b.kind == "bullet" { bullet(b, width) }
      else { paragraph(b, width) }
    }
  },
  {
    set text(dir: ltr)
    beside
  },
)
