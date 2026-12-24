// A cover letter that looks like it belongs to the CV.
#import "base.typ": *
#let width = paper-width - 5cm
#show: setup.with((x: 2.5cm, y: 2.2cm))
#set par(leading: 0.7em)

#header(width, name-size: 1.8em)
#block(above: 1em, below: 2em, line(length: 100%, stroke: 0.8pt + accent))
#for b in cv.blocks { block(above: 1.1em, below: 1.1em, spot(b, width, styled(b.left))) }
