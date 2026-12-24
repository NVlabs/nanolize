You are comparing two pictures, LEFT (the first picture) and RIGHT (the second picture).

Each picture shows frames @SAMPLES@ side by side, from left to right. The shot runs for @DURATION@.
The scene: @SCENE_LINE@ The shot (@SIZE@): @INTENT@ The set, the light and
the camera are identical in both strips. What may differ is what moves in the place besides the camera: things
that sway, drift, turn, flicker or pass.

Look along each strip and find what changes from frame to frame apart from the camera's own move. Then answer
two questions, each with "L", "R" or "tie" (use "tie" only when you really cannot separate them):

1. more_alive: in which strip does more of the place move, in a way a real place would?
2. better: which strip is the better piece of film? Motion that pulls the eye off the subject of the shot, that
   looks mechanical, or that makes the frame busy is weaker than a calm frame.

Also give reason: one short sentence naming what moves in one and not in the other. Reply with JSON only, in
this form: {"better": "L", "more_alive": "R", "reason": "..."}
