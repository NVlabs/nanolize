# Repair the set package @PACKAGES@ in the elected shots

The shot authors have handed in. You have @MINUTES@ minutes. Read `~/work/ORDERS.md` and the previous
reports in `~/work/reports/` first. Look at every view the orders name. In `~/work/out/` the scene
has the assembled set, the chosen light, any later passes and the elected shot modules.
`regions.json` and `CONTRACT.md` say where your work meets the rest.

Change only @MODULES@ and their helper modules with the same stem followed by an underscore.
Keep the package entry points, name prefixes, collections and attachments. A change elsewhere in the
workspace does not travel. Respect the contract, cameras, timing and neighbouring parts. If the cause
lies elsewhere, identify that owner in your report and leave the files as they are.
<!--DATA-->
The data and its bindings are fixed. Keep each driven rig and its motion intact. Check the result against
`~/kit/cards/data.md`.
<!--/DATA-->

Work on the named faults in severity order. Choose the construction that holds up in all the shots.
Test against the actual neighbours with the elected cameras, including contact and indirect light.
For each affected shot run

    blender -b --factory-startup -t 8 -P out/build.py -- --shot ID --preview

Use the shot id in place of ID. Use `--frame N` and `--crop X0 Y0 X1 Y1` with fractions from the top left
for an exact view. Open the pictures. For a movement check the lead-in, event and release.
A package may be absent outside its `only_shots` list. Do not use `--only` for these tests.

A fresh lock checks every dependent shot. A failed build or new rule failure can cost the whole repair.
The reviewers will see the same pixels and frames and answer the same questions in the orders.
A crop that hides the problem proves nothing. Write `~/work/out/OWNERNOTES.md` with each finding id,
the method tried, evidence from your checks and what remains.
