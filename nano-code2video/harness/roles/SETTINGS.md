<!--DECLARE-->

## Settings: the same scene, made again with one thing changed

After this film is finished it may be made again with one thing changed and everything else as it is: the weather,
the hour, a thing that is there or not. Such a thing is a *setting* of the scene. Declare the settings of this scene
in `out/contracts.json`, beside `shots`:

    "settings": {"NAME": {"default": VALUE, "values": [VALUE, OTHER, ...], "what": "what a viewer sees change"}}

- `default` is the film you are making now. Every other value is a film somebody may ask for later, so each must be
  a whole scene that works, not a remark.
- Code reads a setting in one way only: `import settings` and `settings.get('NAME')`. No constant of its own, no
  environment variable, no second copy of a module: one switch must change the whole scene. `out/settings.py` is
  given, like `out/build.py`: leave both as they are.
- Build with another value by adding `--set NAME=VALUE` to any build command. `out/preview/build_report.json` then
  lists under `settings` the values of that build and the settings that nothing read.
- A setting must not move the camera or change its lens, shutter, focus, or the length of a shot: the other film is
  laid over this one frame by frame. It must not change the scene's data either (what a program writes to
  `out/data/`), unless its entry says `"data": true`.
- Keep to few settings (one to three), each of which a viewer sees at once. Say in CONTRACT.md which package answers
  for what under each value, so that every author knows what `settings.get` must switch in their own files.
<!--ASKED-->

The film asks for these settings. Declare them as they are written here; the wording given here is the one that is
kept (write `what` yourself where none is given):

@SETTINGS_LIST@
<!--/ASKED-->
<!--/DECLARE-->
<!--USE-->

## This scene has settings

The scene can be built again with one thing changed, the camera and everything else as they are. Its settings
(`settings` in `contracts.json`):

@SETTINGS_LIST@

What you write must work for every value. Read a setting only with `import settings` and `settings.get('NAME')`,
and see another value by adding `--set NAME=VALUE` to the build command you use anyway; `build_report.json` then
lists under `settings` the values of that build and the settings that nothing read. A setting must not change the
camera, its lens, shutter or focus, or the length of a shot, and not the scene's data (`out/data/`) unless its
entry says `"data": true`.
<!--/USE-->
