# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Nature for outdoor sets: trees, what grows under them, and placing both by the kilometre.

    import sys; sys.path.insert(0, "/home/c2v/kit")
    from flora import scatter            # placing: fields of instances, culling to a camera's path, budgets
    from flora import trees, wind        # trees by code, and their motion (where these modules are installed)
    from flora import under              # ferns, grass, shrubs, dead wood, stones, litter, the floor itself

Read `~/kit/cards/nature.md` first: it says when to take a scan, when a generator and when a field, with the
numbers real places have and what each costs. Nothing is imported here: each module is loaded when it is asked
for, so that a program without Blender (a simulation, a sound program) can still import `flora.scatter` and ask
where things stand.
"""
