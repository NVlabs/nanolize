An automatic check compared every frame of one shot of a film with its neighbours and reported one place where
the picture leaves its own course. Such a place is either part of the film (something that was planned happens
there) or a fault of the picture (a frame that came out wrong, a thing that jumps, a light that fails). You decide
which. You get three frames of the shot at reduced size: BEFORE (just before the place), AT (the place) and AFTER
(just after it).

What the check reported (kind: @KIND@):
FINDING: @SENTENCE@
@OTHERS@

What the plan of the shot says. Nothing else was planned:
PLAN:
@PLAN@
END OF PLAN

Look at the three frames and find what changes at AT against BEFORE and AFTER. Then answer in the form of
schema.json:

- verdict "planned": what changes is what the plan describes, or follows plainly from it (the plan says a lamp
  goes out, and a lamp goes out; the plan says a storm, and the sky lights up).
- verdict "fault": the change is not in the plan and does not follow from it, or it looks like a damaged picture:
  a block or a stripe of wrong pixels, a thing that is in another place for one frame, a part that is missing or
  black, a burst of bright specks.
- verdict "cannot tell": the three frames do not show what the check reported, or both readings are as likely.

reason: one sentence that names what changes in the picture and why you read it so. Do not judge whether the shot
is good; judge only this place.
