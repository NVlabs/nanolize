# Launch profiles

Add `--profile film` to a scene or film launch, or put `"profile": "film"` at the top of its JSON file.
The command line chooses the profile when both name one. Values in the file always win over its defaults,
including zero, false and "off". The other profile, `base`, adds nothing. It is the default.

    tools/launch.sh POOL scene NAME SETTINGS.json --profile film
    tools/launch.sh POOL film NAME SETTINGS.json --profile film

The same option works on `pool/mkrun.py`. It expands the profile before validating the keys and making the run.
The run's `config.json` has the resulting settings, so a restart never consults a newer profile. For a film,
put changes to its own checks at the top level and changes to its scenes' checks in `scene_cfg`. The film
driver still overlays `graphic_cfg` when it gives out a graphic scene. The held folders start empty.

## What film adds

- Each scene clip and each film master gets `master_peak: "fix"`. As in `deliver.py`, allow two tries
  and 3 dB in all. A master can still exceed the ceiling. Read the delivery record.
- A film asks for named moments (`timeline`) and freezes its list of sources before the edit
  (`edit_wait_min: 0`, count immediately). Give it positive minutes to wait for more spare frames.
- A team gets `selfcheck`, `real_check: "notes"` and `closure: "act"`. These ask authors to inspect their
  work, compare with reference pictures where available and follow findings through fixes and finishes.
  Closure keeps its reviewed bounds of one extra round per shot, two extra sessions per scene, eight
  minutes per triage seat and a drop of two judges for a veto. A close look can still veto an improvement
  on the strength of two different answers about an unchanged detail.
- The team's target probes include optical pairs (`pilot_optical`). Its close looks can render inside the
  declared windows (`pilot_close_render`). Both waits take the sum of the probe, extra render and judge
  clocks plus one ten-second poll, rounded up to whole minutes. Normally that gives 28 minutes, with no
  allowance for a queue. The [settings](CONFIG.md) give the costs per candidate, fix and round.
- A continued scene gets the self-check and windowed looks. It keeps its own revision rule. A solo author
  has no team fix stage. The profile sets only the master policy for a standalone solo run.

A profile chooses no budget for the crew, library, subject, look or file path. The defaults above come from
the programs' own limits. No new seat gets a vote.

## Checks off at launch

`film` always runs preflight. For the same check with the original defaults, put `"accept_off": []`
in a base config. Omit both keys for an unchanged launch. A refusal prints every missing action and its
name. Enable the action or put its name in the top-level list. Use the exact names shown, each once.
A name left over from another launch is refused. To check without creating a run, use
`pool/mkrun.py POOL NAME --check-config --profile film --config "$(cat SETTINGS.json)"`, adding
`--script film.py` for a film.

For example, a team without a reference pack can accept the three gaps below.

    {"profile": "film", "accept_off": ["qc_act", "real_check", "shot_readings"]}

For a film the cut and the scene clip have separate checks. This film has research and asks for action on
the quality findings of both. It accepts that readings across cuts are not checked.

    {"profile": "film", "scene_runs": ["one", "two"], "research": true,
     "qc_act": "act", "scene_cfg": {"qc_act": "act"}, "accept_off": ["timeline_runs"]}

A scene waiver in a film has the prefix `scene_cfg.`. Where a graphic override adds a gap, its name begins
with `graphic_cfg.`. The list is saved in `RUN/preflight.json`, repeated at delivery in
`RUN/film/delivery.json` and printed by `report.py`. A waiver is a choice at launch, separate from anything
lost at delivery. A revision cannot inherit the list.

### Which checks count

Preflight checks the switches above and the following actions. Report-only settings count as off.
A disabled `qc` turns off `qc_act`. When it acts, a disabled rerender is named as `qc_again`.
`finish_retry` is already on. Experiments, choices about the crew and look, advisory readers and
optional libraries are outside this list. A partial film waives `edit_sources`, the checks of delivered
frames and live edit sources. A zero wait for farm or preview QC, zero fix time, zero extra author
sessions or zero extra rounds also need an explicit waiver when the corresponding action is on.

The checks that refuse a loss of visible pieces are on by default. Preflight names `r2_guard` when
switched off or given zero `r2_keep`, and `fix_keep` when set to zero. In a simulation it names
`sim_fallback` if provisional motion may pass. With `sound: "follow"` it names `sound_silent_ok`
if a missing track may pass.

For a film revision the profile spells out the defaults for continued scenes' delivery retries, QC, pilot
probes, close looks, judges and `fix_keep` in `scene_cfg`. This keeps an old scene's switches from silently cancelling
a check or turning automatic QC back on. An explicit setting in this launch still wins.

- Automatic QC (`qc_act`) stays an explicit choice. Its review left orders unbound to the cut, receipts
  without file lists still accepted and no automatic recovery from a worse second render.
- `timeline_runs` still has open review findings about solo locks and adoption. For a new standalone
  scene the corresponding switch is `shot_readings`. The timeline of named moments is independent of the order of readings.
- In a revision, `closure` and `real_check` cannot act on continued scenes. Their own close look
  (`revise_close`) can gate a change only with two judge families. It stays at report because an
  unobserved baseline can count against the revision.
- `motion_review` is listed for a scene led by simulation data. It can stop the scene on one seat
  or on a missing draft, so the profile leaves the decision to the operator.

This is a check of settings at launch. Research has yet to produce its photographs, a plan its targets,
and a revision its list of scenes to keep or rebuild. For a revision preflight checks the continuation
path. It cannot certify what later stages actually observed. Check their records at delivery.
