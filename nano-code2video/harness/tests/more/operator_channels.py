# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Exercise the minimum data writer API with a recording double in Blender."""
from _body_util import blender, values

out = blender(r"""
from operate import look, build
import builtins, sys, types
st = look.stand(detail=.4)
fig, m = st['fig'], st['motion']
first = 4
delay = 12
fps = 30
times = first + (m.t0 + np.arange(m.n) / m.rate) * fps - delay

original = builtins.__import__
def broken(name, *args, **kwargs):
    if name == 'channels':
        raise ModuleNotFoundError('missing writer dependency', name='missing_dependency')
    return original(name, *args, **kwargs)
builtins.__import__ = broken
try:
    fig.bake(m)
except ModuleNotFoundError as error:
    assert error.name == 'missing_dependency'
    print('NESTED', 1)
else:
    print('NESTED', 0)
finally:
    builtins.__import__ = original

calls = []
# This accepts exactly the parameters in DESIGN.md, interface 1.
def bake(owner, path, values, rate, index=None, first_frame=1, fps=24, t0=0., every=1):
    x = first_frame + (t0 + np.arange(len(values)) / rate) * fps
    np.testing.assert_allclose(x, times, atol=1e-9)
    assert every == 1
    calls.append((owner.name, path))
    build.write_keys(owner, path, values, x.astype(np.float32))
sys.modules['channels'] = types.SimpleNamespace(bake=bake)
fig.bake(m, first_frame=first, fps=fps, frames_before=delay)
assert len(calls) == len(fig.keyed) > 1
print('CHANNELS', len(calls), fig.readback())
""")
print('\n'.join(s for s in out.splitlines() if s.startswith(('NESTED', 'CHANNELS'))))
assert values(out, 'NESTED') == [1]
calls, err = values(out, 'CHANNELS')
assert calls > 1 and err < 1e-5, (calls, err)
