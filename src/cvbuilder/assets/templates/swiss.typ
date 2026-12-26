// Section names in a narrow column on the left and everything else in one wide column, with much
// white and a large name.
#import "base.typ": *
#let names = 3.5cm
#let gutter = 0.6cm
#let full = paper-width - 3.6cm
#let width = full - names - gutter
#show: setup.with((x: 1.8cm, y: 1.7cm))

#block(below: 2.2em * air, header(full - if cv.photo { 3.4cm } else { 0cm }, name-size: 3.1em, separator: h(1.4em),
  picture: photo(2.6cm)))

#let sections = cv.blocks.fold((), (all, b) => {
  if b.kind == "section" or all.len() == 0 { all + ((b,),) }
  else { all.slice(0, -1) + ((..all.last(), b),) }
})
#for blocks in sections {
  let has-name = blocks.first().kind == "section"
  let rest = if has-name { blocks.slice(1) } else { blocks }
  block(above: 0pt, below: 1em * air, sticky: true, line(length: 100%, stroke: 0.6pt + black))
  block(above: 0pt, below: 1.5em * air, pad(left: names + gutter, {
    // The name stands beside its first line, and is read before it.
    if has-name {
      place(dx: -(names + gutter), box(width: names,
        spot(blocks.first(), names, text(weight: 600, fill: accent, styled(blocks.first().left)))))
    }
    for (n, b) in rest.enumerate() {
      if b.kind in ("entry", "role") {
        row(b, width, above: if n == 0 { 0em } else { 1.05em }, right: body => text(fill: soft, body))
      } else if b.kind == "bullet" { bullet(b, width) }
      else { paragraph(b, width) }
    }
    if rest.len() == 0 { v(1em) }
  }))
}
