"""Integration for the climb. Keep each take's gas and lighting independent."""
import bpy


def finish():
    # In S4 the broad luminous VDB overlaps the long procedural fan. Cycles
    # also evaluates the fan shader at the small steps of the combustion
    # grid. Space the integration samples farther apart in that grid alone.
    # Keep the native simulation resolution, timing and all five lip fields.
    rim = bpy.data.collections.get('RIM_S4')
    fan = bpy.data.objects.get('FAN_EMIT_S4.Wake')
    if rim is None or fan is None or fan.type != 'MESH':
        return
    for obj in rim.objects:
        if obj.type != 'VOLUME' or not obj.name.startswith('RIM_EMIT_S4.VDB_'):
            continue
        grid = obj.data
        if grid.users == 1 and grid.render.step_size == 0.0:
            grid.render.step_size = 4.0
