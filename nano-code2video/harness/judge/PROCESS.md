Watch how the action in @SHOT@ develops. The brief follows.

@BRIEF@

Read the plan below. IDs P1_1, P1_2, P2_1 and so on count processes and their phases from one.
Frame ranges include both ends. Extent is the fraction of the box above the named contrast against
the key, or below it for a negative threshold. Brightness is the mean of the box in stops against
the key. Boxes are fractions from the upper left. Check that the two patches actually mean what
the plan says in these pictures.

@PLAN@

These are @SOURCE@. @VIEWS@
Each P image shows one phase in order. Read the frame stamps. Only consecutive stamps show a step at
film speed. Missing frames are unknown. The machine reports observed duration, ranges and frames
outside either band for each phase. Readings are [extent, brightness] in strip order. A dark key or unreadable patch can leave the measure unknown.
The measurements can be fooled by framing and other light. Check them against what you see.

@TABLE@

Return one row per phase in phases. Give its id, verdict ("pass", "fail" or "not observed"), a frame
shown in that phase's strip (0 if none) and a brief concrete note. Judge timing, extent, brightness,
cause and especially the phase's "never". Cite a visible failure where you find one. For a pass,
the phase and transition must read in the pictures and the timing must be supported. Use "not
observed" if you cannot tell, including a phase with no strip. Do not infer success from an empty
list of excursions. Reply with JSON only.
