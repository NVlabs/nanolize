# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The joined scene of all_joined.py made by ONE session (mode "solo"): the solo text of a long take
(roles/TAKESOLO.md) is the place where take, data, sound, the settings, the small cameras and the operator kit all
have to meet, and no package ran it with another. The same keys, the same checks (_joined.py); the run is kept in
~/work/joined/solo/run."""
from _joined import Checks, config, make, prompt, summary, whole

ck = Checks()
run, starts = make('solo', config(mode='solo'))
print('\n'.join(summary(run, starts)), flush=True)
whole(run, starts, ck, team=False)
text = prompt(run, 'solo')
ck.true('the solo session got the text of a long take, without a template mark', 'long take' in text and '@' + 'DATA_' not in text and '<!--' not in text)
ck.true('the solo session was not told to write sound.py (the sound is made after the picture)', 'sound of this scene is made after' in text)
ck.end('all_joined_solo: the joined scene made by one session, from its hand-over to its film')
