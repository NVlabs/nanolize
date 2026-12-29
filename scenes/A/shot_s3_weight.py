"""Check the roof crew kinematics and hand contact across the cut to A.S4."""
import math

import numpy as np

import base
import shot_s3_kinematics as K


def apply(_unused_swing=None):
    """Verify kinematic & cut-continuity invariants at build time."""
    c83 = K.chalk_cloth(83)
    p57 = base.polish(57)
    pos_err_mm = float(np.linalg.norm(c83['pad'][:2] - np.array(p57['pad'])[:2])) * 1000.0
    yaw_err_deg = abs(math.degrees(c83['yaw'] - p57['yaw']))
    pads0 = np.array([K.chalk_cloth(f)['pad'][:2] for f in range(1, 84)])
    min_8f_cm = min(float(np.linalg.norm(pads0[i + 8] - pads0[i])) * 100.0 for i in range(len(pads0) - 8))
    max_cel_lift_51 = max(K.celery_cloth(f)['lift'] for f in range(1, 52)) * 1000.0
    print(
        'S3 KINEMATICS: Chalk f83->S4 f57 err=%.2fmm %.2fdeg | min 8f travel=%.2fcm | '
        'Celery f01..51 max lift=%.2fmm'
        % (pos_err_mm, yaw_err_deg, min_8f_cm, max_cel_lift_51)
    )
