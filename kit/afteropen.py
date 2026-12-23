import bpy


def after_open(quiet=False):
    if not len(bpy.data.volumes):
        return 0
    import gas
    return gas.restore(quiet=quiet)
