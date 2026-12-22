"""Small corrections at the boundaries of the assembled packages."""
import bpy


def finish():
    # Five drops from the -1.25 m channel went straight through the top
    # of this stool. Slide the whole stool into the space between drips.
    objects = bpy.data.objects
    stool = objects.get("SEATS_seat_02")
    life = bpy.data.collections.get("LIFE")
    if stool is None or life is None or stool.parent is not None:
        return
    x, y, z = stool.location
    if abs(x + 1.091) > .001 or abs(y + 1.248) > .001 or abs(z - .306) > .001:
        return
    if any(o.name.startswith("LIFE_necking tin") and abs(o.location.x + 1.25) < .002
           and abs(o.location.y + 1.20) < .01 for o in life.objects):
        stool.location.x += .065
