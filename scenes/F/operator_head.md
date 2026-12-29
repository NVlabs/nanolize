# Operator head

The head and upper neck in `operator_head.npz` are a cropped adaptation of
MakeHuman's [base mesh](https://github.com/makehumancommunity/makehuman/blob/master/makehuman/data/3dobjs/base.obj)
and [young adult male shape](https://github.com/makehumancommunity/makehuman/blob/master/makehuman/data/targets/macrodetails/caucasian-male-young.target).
Both assets are released under [CC0](https://creativecommons.org/publicdomain/zero/1.0/)
by the [MakeHuman project](https://github.com/makehumancommunity/makehuman/blob/master/LICENSE.md).
Credits include Data Collection AB, Joel Palmius, Jonas Hauquier and Manuel Bastioni.

The archive contains only vertices and quad indices. In the body group of the
base mesh, retain faces with at least one vertex above Y = 5.968 before adding
the target offsets. Remap the used vertex indices in ascending order. Multiply
the final vertex positions by 10000 and round to integers. Each stored unit is
0.01 mm. The Blender script fits this mesh to the collar and adds the eyes,
eyebrows, hair, coloration and gaze. No network access is needed to rebuild it.
