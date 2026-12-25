# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Which measurements a set view makes and where its builder should look in round two."""


def keys(cfg):
    out = {}
    if cfg.get('texture_check', False) is True:
        out['texture_check'] = True
    if cfg.get('texel_check', False) is True:
        if cfg.get('assets') is not True and cfg.get('assets'):
            raise ValueError('texel_check needs a boolean assets grant')
        out['texel_check'] = True
    return out


def notes(pid, views, cfg):
    lines = []
    if cfg.get('texture_check') is True:
        lines.append('Inspect these middle frames for visible repeats and bare areas. A regular pattern or a quiet finish may be deliberate.')
        for sid, view in views.items():
            row = (view or {}).get('texture_check', {}).get(pid, {})
            if not row.get('measured_px'):
                lines.append('- %s texture not observed (%s).' % (sid, row.get('reason', 'no report')))
                continue
            crops = ', '.join('%s in `views/%s`' % (f['kind'], f['file']) for f in row['findings'])
            lines.append('- %s sampled %d of %d pixels, %d in repeats, %d bare. %s' %
                         (sid, row['measured_px'], row['pixels'], row['tiled_px'], row['bare_px'], crops))
    if cfg.get('texel_check') is True:
        lines.append('Middle-frame texture sizes at the camera. Check the largest flagged surface against a known size. '
                     'Minification at a distance can be right.')
        for sid, view in views.items():
            report = (view or {}).get('texels', {})
            rows = report.get('by_package', {}).get(pid, [])
            bad = [r for r in rows if r['findings']]
            where = '`views/%s.json` under `texels.by_package.%s`' % (sid, pid)
            if bad:
                top = bad[0]
                lines.append('- %s flagged %d of %d surfaces, largest %s (%s). See %s.' %
                             (sid, len(bad), len(rows), top['material'], ', '.join(top['findings']), where))
            if not any(r['status'] == 'observed' for r in rows):
                lines.append('- %s density not observed (%s). See %s.' % (sid, report.get('reason', 'no visible sample'), where))
            elif not bad:
                lines.append('- %s sizes and coverage in %s.' % (sid, where))
    return lines
