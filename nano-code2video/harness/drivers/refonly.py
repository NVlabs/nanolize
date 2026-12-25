#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Only the research stage of a scene: one reference pack that several runs of the same scene can share.

    python3 drivers/refonly.py RUN [--term N]

RUN/config.json: scene (the brief), ref_min (default 12), fable (default true), kit. The pack is RUN/ref; give it
to a scene run as "ref"."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lib  # noqa: E402
from lib import KIT, stage  # noqa: E402

RUN = Path(sys.argv[1]).resolve()
TERM = int(sys.argv[sys.argv.index('--term') + 1]) if '--term' in sys.argv else None
CFG = dict(scene=None, ref_min=12, fable=True, kit=None)
CFG.update(json.loads((RUN / 'config.json').read_text()))


def main():
    lib.init(RUN, TERM)
    try:
        text = Path(CFG['scene']).read_text().strip()
        ref = RUN / 'ref'
        stage('0-ref', lambda: dict(parts=lib.research(text, ref, CFG['ref_min'], fable=CFG['fable'], pool='hi',
                                                       kit=Path(CFG['kit']) if CFG.get('kit') else KIT),
                                    pictures=len(list((ref / 'img').glob('*.*')))))
        rc = 0
    except Exception as e:
        rc = lib.failed(RUN, e)
    return lib.finish(rc)


if __name__ == '__main__':
    sys.exit(main())
