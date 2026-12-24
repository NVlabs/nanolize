"""Validate the dry build before rendering the overcast shot."""


def apply(scene):
    # Tyre spray, wiper animation and road materials are selected during scene
    # construction. A lighting change alone cannot turn a rainy build into a dry one.
    if scene.get("weather") != "dry":
        raise ValueError("Build the scene with dry weather before using this look")
    if not scene.world or not scene.world.name.startswith("LOOK_sky"):
        raise ValueError("The dry sky is missing")
    if scene.objects.get("LOOK_direct_sun") is not None:
        raise ValueError("The sunny light is already present. Reload the dry scene.")
    return scene
