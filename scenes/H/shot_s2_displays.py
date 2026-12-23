"""Re-expose only the data on the H.S2 instruments for the earlier cut."""
import math

import bpy
import numpy as np
import base
import region_board as board
import region_plot as plot
import region_scopes as scopes
import region_wings as wings

HANDLE = 8


def _replace(old, new):
    """Keep all users, including the graded materials and their animation."""
    name = old.name
    old.user_remap(new)
    bpy.data.images.remove(old)
    new.name = name


def _clocks():
    # Only the seconds masks change. Leave the original stencils, glass,
    # per-cell filament colours and thermal response in the shot.
    first = math.floor(base.seconds(1))
    last = math.floor(base.seconds(board.END_FRAME))
    for bank, units in (('GET', 6), ('GMT', 5)):
        for digit in (-2, -1):
            mat = bpy.data.materials[f'BOARD_EMIT_{bank}_Step{units+1+digit}']
            tree = mat.node_tree
            gate = next(n for n in tree.nodes if n.label.startswith('Seconds |'))
            mask = gate.inputs[1]
            samples = []
            for second in range(first, last+1):
                f = base.at_second(second)
                ch = base.clock(f, gmt=(bank == 'GMT'))[digit]
                uv = board.address(ch)
                if not samples or samples[-1][1] != uv:
                    samples.append((f-.5, uv))
            for fc in tree.animation_data.action.fcurves:
                if fc.data_path != mask.path_from_id('default_value'):
                    continue
                fc.keyframe_points.clear()
                for f, uv in samples:
                    key = fc.keyframe_points.insert(f, uv[fc.array_index])
                    key.interpolation = 'CONSTANT'
                fc.update()


class _Sheet(wings.Projector):
    """Expose a previous reading through the head handle, before the f1 latch."""
    def strip(self, name, box, frames, draw, ink=True):
        if name not in ('Current', 'Retained'):
            return super().strip(name, box, frames, draw, ink)

        def sample(layer, frame):
            # Both banks load together at startup. Each subsequent lower
            # bank takes its sample from one frame before its exposure.
            if frame < 1 and name == 'Retained':
                frame += 1
            draw(layer, frame)

        super().strip(name, box, [1-HANDLE, *frames], sample, ink)


def _range_strip(p):
    """Finish the fixed line at the head handle. Let the nib draw up to f1."""
    # The range printer uses its frame one as the end of the permanent
    # slide. Move its origin back, keeping every subsequent return and
    # the f56 stored cross on the original played frames.
    epoch = base.START_TICKS['S2']
    times, marks, last = wings.RETURN_FRAMES, wings.FRESH_SAMPLES, wings.LAST
    try:
        base.START_TICKS['S2'] = epoch - HANDLE
        wings.RETURN_FRAMES = (1, *(f+HANDLE for f in times))
        wings.FRESH_SAMPLES = tuple((s, f+HANDLE if s == 'S2' else f) for s, f in marks)
        wings.LAST = last + HANDLE
        wings.charts(p)
    finally:
        base.START_TICKS['S2'] = epoch
        wings.RETURN_FRAMES, wings.FRESH_SAMPLES, wings.LAST = times, marks, last


def _side_screens():
    # Reprint at the original sizes and tab stops. Transfer only the art
    # and the UVs needed to select each exposure. The projectors retain
    # their original density response, light curves and surface treatment.
    for i in (*wings.TABLES, wings.PLOT):
        if i == wings.PLOT:
            p = wings.Projector(i)
            _range_strip(p)
        else:
            p = _Sheet(i)
            wings.sheet(p)
        live = bpy.data.materials['WINGS_EMIT_'+p.name].node_tree
        action = p.tree.animation_data.action
        for node in p.tree.nodes:
            if node.type == 'TEX_IMAGE':
                _replace(live.nodes[node.name].image, node.image)
            elif node.bl_idname == 'ShaderNodeVectorMath':
                live.nodes[node.name].inputs[1].default_value = node.inputs[1].default_value
                if node.operation != 'MULTIPLY_ADD':
                    continue
                path = node.inputs[2].path_from_id('default_value')
                src = action.fcurves.find(path, index=1)
                dst = live.animation_data.action.fcurves.find(path, index=1)
                offset = HANDLE if i == wings.PLOT else 0
                dst.keyframe_points.clear()
                for k in src.keyframe_points:
                    key = dst.keyframe_points.insert(k.co.x-offset, k.co.y)
                    key.interpolation = 'CONSTANT'
                dst.update()
        bpy.data.materials.remove(p.mat)
        bpy.data.actions.remove(action)


def _tail(i, frames):
    """Print the new exposures onto the existing transparent plot carrier."""
    name = ('PLOT_HeightTail', 'PLOT_VelocityTail')[i]
    mesh = bpy.data.objects[name].data
    nodes = mesh.materials[0].node_tree
    gate = next(n for n in nodes.nodes if n.label == 'Writing head gate')
    image = bpy.data.images[name]
    # Use precisely the same plane, UV pitch and resolution as the shot.
    count = round(1 / mesh.uv_layers.active.data[2].uv.x)
    n, m = (s // count for s in image.size)
    a, b = mesh.vertices[0].co, mesh.vertices[2].co
    x, z, w, h = a.x, a.z, b.x-a.x, b.z-a.z
    film = plot.Plate(x, z, w*count, h*count, n*count, m*count)
    fixed = plot.Plate(x, z, w, h, n, m)
    field = plot._transmission(fixed)
    seam = plot.START-8
    plot._trace(fixed, i, seam, plot.START)
    slides = []
    for j, f in enumerate(frames):
        end = base.PDI_BACK + base.seconds(f)
        tile = plot.Plate(x, z, w, h, n, m)
        plot._trace(tile, i, seam, end)
        np.subtract(tile.plate, fixed.plate, out=tile.plate)
        plot._receipts(tile, i, end)
        tile.plate *= field[:, :, None]
        row, col = divmod(j, count)
        film.plate[row*m:(row+1)*m, col*n:(col+1)*n] = tile.plate
        slides.append((f-.5, (col/count, row/count, 0)))
    _replace(image, film.image(name.removeprefix('PLOT_')))
    plot._key(nodes, gate.inputs[1], 'default_value', slides)


def _centre():
    # Take the seven-frame gates from the delivered exposure, including
    # the two negative keys added by _lead_in. Both reticles and both
    # diffuse images move with their corresponding strip at closed shutter.
    cross = bpy.data.objects['PLOT_Cross']
    timing = cross.animation_data.action.fcurves.find('location', index=0)
    frames = [round(k.co.x+.5) for k in timing.keyframe_points]
    # The delivered fixed slide extends to PDI +322, which would put ink
    # ahead of the new opening position. End at the preceding whole sample.
    old = plot.START
    try:
        plot.START = math.floor(base.PDI_BACK + base.seconds(frames[0]))
        _replace(bpy.data.images['PLOT_LP0317_0047'], plot._slide())
        for i, parts in enumerate((('Cross','HeightScatter'), ('Velocity','SpeedScatter'))):
            _tail(i, frames)
            positions = [(f-.5, plot.TIP[i](f)) for f in frames]
            for part in parts:
                ob = bpy.data.objects['PLOT_'+part]
                plot._key(ob, ob, 'location', positions)
    finally:
        plot.START = old


def retime(scene):
    # The scene and all performances have already been keyed. Give only
    # the instrument printers the earlier epoch, then restore the survey.
    old = base.START_TICKS['S2']
    try:
        base.START_TICKS['S2'] = old - 23*base.FPS
        if 'BOARD_EMIT_GET_Step6' in bpy.data.materials:
            _clocks()
        if 'PLOT_Cross' in bpy.data.objects:
            _centre()
        if 'WINGS_EMIT_Descent' in bpy.data.materials:
            _side_screens()
        if 'SCOPES_Monochrome' in bpy.data.images:
            # Only the pictures change. Preserve the original scan timing,
            # exposure, reflected light and the independent desk lamps.
            atlas, _ = scopes.screen_atlas()
            _replace(bpy.data.images['SCOPES_Monochrome'], atlas)
    finally:
        base.START_TICKS['S2'] = old
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
