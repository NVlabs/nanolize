# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fitout: what the inside of a working place is made of. A cockpit, a cab, a workshop, a lab, a ship's bridge, a
kitchen, a machine room: all of them are bought and fitted things, and it is the small ones that make the place
real. Read `~/kit/cards/fitout.md` first; it says how much small detail a real place has and which call makes it.

    import sys; sys.path.insert(0, "/home/c2v/kit")
    from fitout import parts            # and, where they exist: from fitout import panels, wear

    parts    manufactured detail as one-line calls that look right at 30 cm: fasteners in real sizes and rows of
             them as instances, welded tube frames with coped joints and weld beads, folded and swaged sheet,
             cables, hoses, looms and pipes that hang between their clips and end in real fittings, webbing with
             stitching and buckles, seams, pads, nets, covers, and a stock of small bought things
    panels   things with type and read-outs: switch panels, labels, placards, gauges, displays that follow data
             (`~/kit/fitout/CARD_panels.md`)
    wear     the materials of a working place and their age: what each is made of, and dust, scuffs, polish and
             repairs where use puts them (`~/kit/fitout/CARD_wear.md`)

Everything these modules make is plain meshes, node trees and keyframes: it lives in the saved file and renders
on the farm with Python switched off. The modules do not import each other; each works alone. `parts` leaves
every part with one material slot per real material and gives the materials fixed names (`FIT_zinc`,
`FIT_rubber`, `FIT_webbing_red` ...), so that `wear` can age them and a builder can swap them.
"""
