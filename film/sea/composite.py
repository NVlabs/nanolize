"""Combine the wing-root sheet and the detached fringe at native resolution."""

import cv2
import numpy as np

# Inner density, advection, far edge (in a 1280-wide projection), near-side limit.
BLEND = {
    817: (1.04, .235, 208., .12),
    818: (.85, .40, 157., .22),
    819: (.58, .615, 84., .33),
    820: (.275, .80, 14., .385),
    821: (.065, .99, -85., .41),
    822: (.00, 1., -185., .48),
}
# Residual rim and core opacity. F817 uses the unthinned outer pass.
OPACITY = {
    818: (.94, .69),
    819: (.81, .295),
    820: (.60, .128),
    821: (.37, .065),
    822: (.34, .05),
}
LINEAR = np.power(np.arange(65536, dtype=np.float32) / 65535, 2.4)


def smooth(x):
    t = np.clip(x, 0., 1.)
    return t * t * (3 - 2 * t)


def thin(frame, fringe, clear, x, normal):
    """Expose the fin through the hollow centre. Keep the far rim visible longer."""
    rim, core = OPACITY[frame]
    hollow = 1. - smooth((np.abs(normal + 17.) - 29.) / 119.)
    limit = 1. - smooth((x - 320.) / 390.)
    cover = rim + (core - rim) * hollow * limit
    change = np.max(cv2.absdiff(fringe, clear), axis=2).astype(np.float32) / 257.
    tau = ((1. - cover) * smooth((change - 3.) / 12.))[:, :, None]
    light = LINEAR[fringe] * (1 - tau) + LINEAR[clear] * tau
    # Quantize the thinned pass before computing its difference from the plate.
    return np.rint(np.power(light, 1 / 2.4) * 65535).astype(np.uint16)


def combine(frame, sheet, fringe, clear):
    """Composite three graded RGB48 exposures, reusing the sheet as output."""
    density, drift, edge, near = BLEND[frame]
    x = np.arange(3840, dtype=np.float32) / 3.
    for start in range(0, 2160, 120):
        rows = slice(start, start + 120)
        y = np.arange(start, start + 120, dtype=np.float32)[:, None] / 3.
        normal = (y + .394 * x - 644.) * .93  # projected distance from the aircraft axis
        outer = fringe[rows]
        if frame in OPACITY:
            outer = thin(frame, outer, clear[rows], x, normal)

        tip = smooth((x - edge + 43.) / 112.)
        side = smooth((normal + 116.) / 139.)
        far = smooth((-normal - 65.) / 99.)
        air = drift * tip * (1 - side * (1 - near))
        air *= 1 - .82 * smooth((y - 648.) / 70.)
        air *= 1 - .52 * smooth((x - 520.) / 145.) * far

        plate = clear[rows].astype(np.float32)
        bonded = sheet[rows].astype(np.float32) - plate
        torn = outer.astype(np.float32) - plate
        # Subtract the shared opacity only along rays that see both layers.
        overlap = (np.clip(bonded.mean(2) / 55. / 257., 0., 1.) *
                   np.clip(torn.mean(2) / 55. / 257., 0., 1.))
        t = air[:, :, None]
        value = (density * bonded + t * torn -
                 (density * t) * overlap[:, :, None] * np.minimum(bonded, torn))
        sheet[rows] = np.rint(np.clip(plate + value, 0, 65535)).astype(np.uint16)
    return sheet
