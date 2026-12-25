# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Boundary cases for mount measurements, post configuration and revision protection."""
import sys
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit'), str(tree / 'kit/lensfilm')]
import cammount
import lensfilm
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lookfarm
import revise

shift = np.zeros((30, 2))
shift[0, 0] = 100
m = cammount.of_track(shift, 30, 1080, width=1920)
assert m['samples'] == m['source']['frames'] == 31
assert abs(m['across']['step_rms_height'] - 100 / (1080 * np.sqrt(30))) < .00002
angle = np.arange(1001) / 100
m = cammount.measure(np.column_stack((angle, angle)), 100, 24)
assert abs(m['across']['step_rms_deg'] - 1 / 24) < .0001
angle = (-1.0) ** np.arange(300)
m = cammount.measure(np.column_stack((angle, angle)), 30)
assert abs(sum(m['across']['fast_power_share'].values()) - 1) < .003
look = lensfilm.load_look(lookfarm.camera('{"look":"none"}', {'film_look_camera': 'dash'}))
assert lensfilm.camera_of(look, {})['kind'] == 'dash'
a = dict(camera_path=[dict(lens=16, projection=['PANO'], readout=['TOP', .1])])
b = dict(camera_path=[dict(lens=16, projection=['PERSP'], readout=['NONE', .1])])
assert revise.changed(a, b, ['camera', 'shutter']) == ['camera', 'shutter']
assert revise.changed(a, a, ['camera', 'shutter']) == []
print('camera boundaries passed')
