# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The set preview of a scene with settings builds each shot in a Blender of its own. What its report says of the
settings is what all those builds read together: a setting only the first shot reads is not `unread` because the
last shot did not read it, and a name one build asked for that the contract does not have is `undeclared`.
(From the review of the first version, where the report was the last build's.)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *  # noqa: E402,F401,F403
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _variant_util import blender, give_settings  # noqa: E402

s = module()
scene(s, True)
d = s.SET
give_settings(d, kit())                             # the build script of a scene with settings, and out/settings.py
path = d / 'base.py'
path.write_text(path.read_text() + """
    if sid == 'S1':
        import settings
        assert settings.get('hour') == 12
        settings.get('missing', False)
""")
write(d / 'contracts.json', dict(lib.read_json(d / 'contracts.json'), settings=dict(hour=15, tide=2)))
blender('--factory-startup', '-P', d / 'build.py', '--', '--preview', '--width', 128, '--samples', 1, '--children', 1, '--set', 'hour=12', cwd=d.parent)
report = lib.read_json(d / 'preview/build_report.json')['settings']
print(report)
assert report['given'] == {'hour': 12}, report
assert report['unread'] == ['tide'] and report['undeclared'] == ['missing'], report
assert not list(d.glob('.settings-reads-*'))        # the folder the builds reported into is gone
print('ok')
