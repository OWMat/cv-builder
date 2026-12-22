// Single-column, ATS-friendly CV on A4. All content arrives as JSON from Python.
#let cv = json(bytes(sys.inputs.data))

#set document(title: cv.name + " - CV", author: cv.name)
#set page(paper: "a4", margin: (x: 1.5cm, y: 1.6cm))
#set text(font: "Libertinus Serif", size: 10.5pt, lang: cv.language, hyphenate: false)
#set par(leading: 0.55em, spacing: 0.6em)
#set list(indent: 0.3em, body-indent: 0.5em, spacing: 0.65em)

#let section(title, body) = {
  block(
    above: 1.2em,
    below: 0.75em,
    width: 100%,
    sticky: true,
    stroke: (bottom: 0.6pt),
    inset: (bottom: 0.35em),
    text(size: 12.5pt, weight: "bold", title),
  )
  body
}
#let row(left, right) = block(
  above: 0.9em,
  below: 0.65em,
  sticky: true,
  grid(columns: (1fr, auto), column-gutter: 1em, left, right),
)
#let bullets(items) = if items.len() > 0 {
  list(..items.map(b => {
    if b.label != none [*#b.label:* ]
    b.text
  }))
}

#align(center)[
  #text(size: 21pt, weight: "bold", cv.name)
  #v(-0.5em)
  #text(size: 9.5pt, cv.contact.map(c => {
    if c.url == none { c.text } else { link(c.url, underline(offset: 2pt, c.text)) }
  }).join("  |  "))
]

#let render = (
  profile: () => cv.profile,
  experience: () => for job in cv.experience {
    row([*#job.org*], job.location)
    if job.team != none { block(above: 0.6em, below: 0.6em, text(size: 10pt, job.team)) }
    for role in job.roles {
      row(
        {
          text(weight: "semibold", role.role)
          if role.tools != "" [ | #emph(role.tools)]
        },
        role.period,
      )
      bullets(role.bullets)
    }
  },
  projects: () => for p in cv.projects {
    row(
      {
        [*#p.name*]
        if p.url != none [ | #link(p.url, p.link)]
        if p.tools != "" [ | #emph(p.tools)]
      },
      none,
    )
    bullets(p.bullets)
  },
  education: () => for e in cv.education {
    row([*#e.degree*, #e.school#if e.grade != "" [ | #e.grade]], e.period)
    bullets(e.bullets)
  },
  courses: () => list(..cv.courses),
  skills: () => for s in cv.skills { block(above: 0.7em, below: 0.7em)[*#s.label:* #s.text] },
)

#for name in cv.sections { section(cv.titles.at(name), (render.at(name))()) }
