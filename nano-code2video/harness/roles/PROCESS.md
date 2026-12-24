
## Plan events that have a shape in time

In each shot of contracts.json give `processes`, a list. When the brief calls for something to happen,
plan its visible stages. Include the onset, main change, aftermath or held state as relevant. Use []
only where there is no such process. This is in addition to events. Give the shot author and the judges
a test that could fail. Derive ranges from the brief, references or physical reasoning and name the
source, including your assumptions. Choose a framing and a comparison patch that make the test useful.

Each entry has these fields.

- `what` and `source` are strings. `box` covers the action and `key` covers a nearby stable, key-lit
  surface. Both are [left,top,right,bottom] fractions of the picture from its upper left. A broad field
  the subject moves into or out of can work better than a box intended to follow a moving subject.
- `threshold_ev` is a signed contrast in stops relative to the mean of the key patch. For a bright
  change, use a positive value to count pixels at least that far above the key. For a shadow or dark
  shape use a negative value to count pixels at least that far below. Zero counts at or above the key.
- `phases` is a nonempty list in time order. Each row must give `phase` (name), `frames` (first and last
  inclusive, shot frames from 1, no overlaps), `extent` (minimum and maximum fraction of the box meeting
  the threshold), `brightness` (minimum and maximum mean of the whole box against the key, in stops)
  and `never` (a concrete visible event that would contradict the brief in this phase). Duration is
  last minus first plus one. Each pair is a JSON array of two numbers. Use plausible ranges for the
  whole phase. These are rough readings from the displayed image. A judge will also check the action
  itself in a strip, including any forbidden event that the numbers would miss.
