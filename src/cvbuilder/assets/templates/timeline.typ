// Dates in the margin, and a line with a dot for every job, so a reader can follow your career.
#import "base.typ": *
#let margin = 3.3cm
#let gutter = 0.95cm // the line runs through the middle of it
#let full = paper-width - 3.4cm
#let width = full - margin - gutter
#show: setup.with((x: 1.7cm, y: 1.6cm))

#let track = accent.lighten(65%)
#let dated(b, dot) = block(
  above: 1em * air,
  below: 0.65em * air,
  sticky: true,
  pad(left: -(margin + gutter), spot(b, full, {
    if dot {
      place(dx: margin + gutter / 2 - 2.6pt, dy: 0.12em, circle(radius: 2.6pt, fill: accent, stroke: 1.5pt + white))
    }
    grid(
      columns: (margin, 1fr),
      column-gutter: gutter,
      align: (right + top, left + top),
      text(size: 0.92em, fill: soft, styled(b.right)), sized(b, styled(b.left)),
    )
  })),
)

#block(below: 1.6em * air, grid(
  columns: (margin, 1fr),
  column-gutter: gutter,
  align: (right + horizon, left + horizon),
  photo(2.5cm, radius: 50%),
  header(width, name-size: 2.5em),
))

#let sections = cv.blocks.fold((), (all, b) => {
  if b.kind == "section" or all.len() == 0 { all + ((b,),) }
  else { all.slice(0, -1) + ((..all.last(), b),) }
})
#for blocks in sections {
  // Next to an employer with roles stands a place, such as "Rotterdam", and that needs no dot.
  let has-roles = blocks.any(b => b.kind == "role")
  let content = for b in blocks {
    if b.kind in ("entry", "role") { dated(b, b.right.len() > 0 and (b.kind == "role" or not has-roles)) }
    else if b.kind == "bullet" { bullet(b, width) }
    else if b.kind != "section" { paragraph(b, width) }
  }
  if blocks.first().kind == "section" {
    block(above: 1.9em * air, below: 0.8em * air, sticky: true, pad(left: margin + gutter,
      spot(blocks.first(), width, text(size: 1.2em, weight: 600, fill: accent, styled(blocks.first().left)))))
  }
  let has-dates = blocks.any(b => b.kind in ("entry", "role") and b.right.len() > 0)
  let stroke = if has-dates { (left: 0.8pt + track) } else { none }
  pad(left: margin + gutter / 2, block(width: 100%, stroke: stroke, inset: (left: gutter / 2), content))
}
