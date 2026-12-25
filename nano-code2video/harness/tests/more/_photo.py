# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The calibration set shared by the photographic seat tests."""
from _revise import tree

pack = tree / 'tests/data/real/pack/img'
trees = tree / 'kit/flora/thumbs'
examples = [dict(file=str(pack / ('photo_' + n + '.jpg')), truth='photo', source='Poly Haven, tests/data/real/README.md')
            for n in ('forest', 'park', 'forest_slope')]
examples += [dict(file=str(trees / (n + '.jpg')), truth='render', source='Blender, kit/flora')
             for n in ('oak', 'birch', 'spruce')]
