# The dressed adult

These are prepared [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) data from MakeHuman.
No add-on code, motion, training set or fitted scan is included.
See [the MPFB asset licence, section C](https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md),
[the note on making another character generator](https://www.makehumancommunity.org/mpfb/faq/build_other_chargen.html)
and [the listing of system assets](https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html).
The mesh and clothing headers also name the September 2020 CC0 release. The weights carry their licence.

* [MPFB2 2.0.18](https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip)
  has SHA256 `c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad`.
  Uses hm08 base.obj, the CMU MB rig's joint names and weights, the young male base target
  and both extremes of weight at average muscle. The hands come separately from this same
  source via `closeup/hand.py` and `~/assets/closeup`. See that folder's LICENCE.md.
* [MakeHuman system assets CC0](https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip)
  has SHA256 `b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107`.
  Uses male_casualsuit01 and 05, shoes02, short04, eyebrow001 and high-poly eyes with brown irises.
  The diffuse skin texture is middleage_lightskinned_male. Source paths are in `prepare.py`.

With ffmpeg on PATH, in kit/people run

    ~/blender/4.5/python/bin/python3.11 prepare.py add-on-mpfb-v2.0.18.zip makehuman_system_assets_cc0.zip hm08

This fits each proxy on body helpers for all three builds, transfers weights to the people's
22 bones, keeps four influences, binds in metres and reduces maps for the tested sizes.
Build is linear interpolation in the fitted meshes. It has no units or claim to be a percentile.
Stature scales the rig from its 1.76 m rest pose. The adult range and the fractions for
upper arm (0.182), forearm (0.150), hand (0.108), sleeve cap and neck come from
`operate/body.py`'s MEASURES (Drillis and Contini, *Body Segment Parameters*, and ANSUR).
The legs keep the capture kit's 0.430 and 0.410 m segments to preserve the recorded stride and
plants. These are about 0.244 and 0.233 of stature. The footwear bends at the ball on the sole.
The face has no animation. Garments have their own geometry and weights. Creases are a relief texture
in rest coordinates, strongest at elbows, knees and hems. There are no cloth dynamics.

The relaxed hand uses mean finger flexions rounded to degrees from
[Ingram et al., The statistics of natural hand movements, Table 1](https://researchportal.plymouth.ac.uk/files/39111842/IngKorHowWol2008.pdf#page=6).
Spread and thumb base stay at the hand kit's rest. Point straightens the index and open
straightens the fingers. These are static poses, with the wrist aligned to the forearm.
The capture library supplies the motion and has separate credit and release terms in
`~/assets/mocap/LICENCE.md`. Those conditions still apply.
