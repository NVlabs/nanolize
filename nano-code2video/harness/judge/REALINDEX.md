@HEAD@ They were collected as reference material for a film. Say of each one
whether it is a photograph and what it shows, so that it can later be put beside other pictures of the same kind
of thing.

For every picture, in order:

- name: "P1", "P2" and so on.
- camera: was this picture, as a whole, taken by a camera pointed at the real world?
    "yes"     one photograph, or one frame of filmed footage, of any age and quality (black and white, grainy,
              scanned, blurred: all of these count)
    "partly"  photographs with something added or put together: a collage or a strip of several pictures; a
              photograph with drawn marks, large captions or a logo over it; a photograph of a screen, a page or a
              print
    "no"      a drawing, a painting, a diagram, a plan, a chart, a map, a page of text; a computer-made picture (a
              3D render, a game, a generated image); anything else that is not a photograph
  Answer by what you see. "yes" only when nothing in the picture makes you doubt that a camera took it.
- kinds: one to four kinds of thing that fill a good part of the picture and could be compared with another
  picture of the same kind of thing, the largest first. Each a plain lowercase noun, or two words with the general
  noun last (in the form of "brick wall", "tree trunk", "river bank", "face", "sky", "crowd", "machine part"). No
  names of people, places, makers or models, and no words of mood.@VOCABULARY@
- boxes: up to three places where one of these kinds fills a region of the picture, so that a square can be cut
  there: the kind, and the region as x0, y0, x1, y1 in thousandths of the picture's width and height, counted
  from the top left corner (0 to 1000, x0 < x1, y0 < y1). Only regions at least a quarter of the picture wide and
  a quarter high. An empty list when the kind fills the picture anyway, or when nothing can be cut cleanly.

Reply with JSON only, in this form, with one entry for each picture:
{"pictures": [{"name": "P1", "camera": "yes", "kinds": ["brick wall", "doorway"], "boxes": [{"kind": "brick wall", "x0": 0, "y0": 100, "x1": 600, "y1": 900}]}]}
