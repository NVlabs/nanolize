# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The names that more than one program needs. Keep the different policies separate."""

# The scheduler and kit notes agree on these contract writers. Camera notes also go to the graphic designer.
SOLO_ROLES = ('SOLO.md', 'TAKESOLO.md')
CONTRACT_ROLES = ('LEAD.md',) + SOLO_ROLES
CAMERA_LEADS = CONTRACT_ROLES + ('GRAPHIC.md',)
SHOT_ROLES = ('SHOT.md', 'FIX.md', 'REVISE.md')

# Both use the configured role even when a long take selects another text.
DATA_SOLO_ROLES = (None, 'SOLO.md')
SOUND_SOLO_ROLES = ('SOLO.md', 'GRAPHIC.md', 'GRAPHIC_SEQ.md')

# The reference lists all the drivers. The node checks separately whether
# a run opens a farm and how long it can still ask for sessions.
FILM = 'film.py'
HERO = 'hero.py'
COMPARE = 'compare.py'
DENOISE = 'dnexp.py'
REFERENCE = 'refonly.py'
DRIVERS = (('sched.py', 'scene'), (FILM, 'film'), (HERO, 'hero test'), (COMPARE, 'comparison'),
           (DENOISE, 'denoise test'), ('relook.py', 'relook'), (REFERENCE, 'reference only'))
NO_FARM = (FILM, HERO, COMPARE, DENOISE, REFERENCE)
LAST_SESSION_STAGE = ((FILM, '1-show'), (HERO, '1-build'), (COMPARE, None))

# The order in which redo discards stages. The scheduler suggests where to
# restart according to which group the interrupted stage belongs to.
SHOT_STAGES = ('4-shots', '4-owner', '5-fix', '5b-look')      # 4-owner: only with owner_rounds (owner_stage.py)
FARM_STAGES = ('6-farm', '6b-qc', '7-film')
STAGE_ORDER = (('0-ref', '0-adopt', '1-design', '1-lead', '1-solo', '2-build', '3-look')
               + SHOT_STAGES + ('5-revise',) + FARM_STAGES)
COMMON_RESTARTS = ('6-farm', '7-film')              # allowed even for solo and continued scenes
DATA_SNAPSHOTS = ('3-look', '4-shots', '4-owner')   # set snapshots that must contain the chosen data
SELECTION_STAGES = ('1-solo', '4-shots', '5-fix', '5b-look')      # end times in a farm hold
ADOPT_STAGES = ('1-lead', '2-build', '3-look')      # stages kept from a delivered scene
FINAL_SHOTS = ('5-revise', '5b-look', '5-fix')      # where to look for the versions delivered, last first

# The Python that has numpy is Blender's own. On a compute node its path comes from the site file
# (siteconf.site().blender_py); inside a session's sandbox box.sh shows that Blender as ~/blender, so there it is
# the same for every site. Roles and the kit say the second in their own text.
SANDBOX_PY = '~/blender/4.5/python/bin/python3.11'
