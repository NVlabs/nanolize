"""Keep local lamp sampling inside Columbia, even at the longest range."""
import bpy


def finish():
    # At GET 048:33 the area lights are ~304,000 km from Earth's centre.
    # Sampling them there sends costly shadow rays into the millimetre-scale
    # fittings for no measurable illumination. Keep the Sun link in setup_shot.
    lamps = []
    for name in ('BASE_LAMP_Spill', 'BASE_LAMP_Liner'):
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT' and ob.light_linking.receiver_collection is None:
            lamps.append(ob)
    if not lamps:
        return

    exterior = []
    for name in ('EARTH', 'MOON', 'CORONA'):
        for prefix in ('', 'PROXY_'):
            group = bpy.data.collections.get(prefix + name)
            if group:
                exterior.append(group)
    if not exterior:
        return

    # An unlinked collection is a receiver list only. Exclusion keeps future
    # cabin additions lit without requiring them to be listed here.
    receivers = bpy.data.collections.new('FINISH_CabinReceivers')
    for group in exterior:
        receivers.children.link(group)
    for member in receivers.collection_children:
        member.light_linking.link_state = 'EXCLUDE'
    for lamp in lamps:
        lamp.light_linking.receiver_collection = receivers
