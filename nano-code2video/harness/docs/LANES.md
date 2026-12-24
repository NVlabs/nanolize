# The optional lanes: graphics on the picture, 2D design sequences, archive material, people

Operator notes. Everything here is off unless the film's own `config.json` turns it on, and even then nothing
starts unless a scene or a shot asks for it. With every switch off the scheduler hands out exactly the tasks and
prompts of a tree without the lanes (`tests/more/gfx_off.py`).

## Switches (film `config.json`)

| key | default | values |
|---|---|---|
| `design` | `"off"` | `"onpicture"`: labels, captions and counters may be laid over finished shots. `"full"`: also scenes of the kind `graphic` may be 2D design sequences drawn by a page |
| `design_route` | `"web"` | `"web"`: a sequence is painted by the headless browser on CPUs. `"blender"`: it is built and rendered like a scene (the role as it was before the lanes; needs no browser) |
| `archive` | `false` | `true`: outside photographs, scans, footage and sound may enter, only as items of a pack whose manifest records each licence text |
| `archive_pack` | none | a folder with a finished pack (`MANIFEST.json`, `files/`); without it one web session makes the pack before the showrunner starts |
| `people` | `false` | `true`: scenes may place distant and middle-distance figures driven by motion capture |
| `assets_dir` | `ROOT/assets` | where the browser, the fonts and the motion-capture library lie on the scheduler's side (ROOT: the harness root, the folder that holds `exp/`) |

A misspelt value turns the lanes off for that film and is said in the film's log (`lanes: config error`). The
brief wins: a film whose brief forbids text on the picture keeps `design` off, and then no contract can ask for it.
`python lanework/lanes.py show CONFIG.json` prints what a config turns on and what is missing on disk. Every key of the
lanes stands in `docs/CONFIG.md` (rows marked `gfx`), so `pool/mkrun.py` accepts them and refuses a misspelt one.

## Who asks, and when anything starts

Triggers are per scene and per shot, never for a film:

1. **The showrunner** writes in a scene's row of `film.json`: `"info": [{"form": "onpicture" | "sequence", "shot":
   ..., "says": ..., "from": "director" | "brief"}]`, `"archive": ["id", ...]`, `"people": "who, where, what"`.
   A scene of the kind `graphic` is a 2D sequence only with a `sequence` trigger; when the film allowed graphic
   scenes only through `design: full`, a graphic scene without one becomes an ordinary scene.
2. **The lead** of a scene answers one question for each shot it writes (default: no) and, for a yes, puts
   `"info": {"form": "onpicture", "says": ..., "from": "director"}` into that shot's row of the contract.
3. **The cold read** of the plan: for each shot named in `RUN/plan/untold.json` that has no `info`, one session
   that sees the shot as it stands is asked the director's question (`judge/INFONEED.md`, task `need_SID`,
   default answer no). The scheduler reads `plan/untold.json` and asks only when the file exists.

What then runs in a scene (all on CPUs, none with a GPU):

| task | when | what |
|---|---|---|
| `gfx_SID` | beside the farm | design session: lays out the graphics of one shot from its saved file (`roles/GRAPHIC_ONPIC.md`) |
| `gfxp_SID` | after the farm | tracks the shot again, paints, prints over the farm's frames into its own folder, verifies, writes the pairs |
| `gk_SID_V_J` | after the print | the blind comparison through the usual judges (`judge/INFOKEEP.md`): `gfx_pairs` frames, `gfx_judges` Codex judges each, one Claude judge more when `fable` is on |
| `ppl_SID`, `arc_SID` | beside the farm | checks of the saved shot: the people as the kit asks; no outside file that is not an admitted item of the pack |
| `design`, `design_frames` | in place of every other stage | a 2D design sequence: one session writes the page, one task checks, paints and delivers it; stages `1-design`, `6-farm`, `7-film` |

**Keep rule.** The version with graphics goes into the clip only if it wins "the viewer understands more" and
does not lose "fits the film" (`lanes.keep`). Otherwise, and whenever a session fails, leaves nothing usable or
is late, the plain frames go on. The farm's frames are never changed; the film driver takes a kept shot's frames
from `RUN/lanes/kept.json` after reading them against their receipts again.

**Nothing optional stops a scene.** Every call of the lanes returns its empty value on an error and writes the
error to `RUN/lanes/record.json`. Waits are bounded: the print and the vote together by `gfx_wait_min`, every
task by its own clock. A stranger found by the archive check does not stop the scene: it is recorded and the
film's licence record says that the film must not be released.

## Config keys of a scene (set in the film's config, passed on to its scenes)

| key | default | meaning |
|---|---|---|
| `gfx_min` | 20 | minutes of a design session |
| `gfx_print_min` | 20 | minutes of a print task |
| `gfx_wait_min` | 45 | the longest the clip waits for design, print and vote together |
| `gfx_pairs` | 2 | frames compared, each with and without the graphics |
| `gfx_judges` | 2 | Codex judges per frame |
| `gfx_model` | `codex` | the model of the design sessions |
| `lane_check_min` | 10 | minutes of a people or archive check |
| `design_paint_min` | max(20, 0.2 x frames) | minutes of the paint task of a 2D sequence |
| `archive_min`, `archive_model` | 25, `codex` | the session that makes the archive pack (film) |

Keys the film driver sets for one scene from its row: `design`, `design_info`, `design_seq`, `solo_role`,
`archive`, `archive_items`, `archive_pack`, `people`, `people_brief`.

## Where the calls are

`sched.py` (16 lines): the object `LANES = lanerun.Lanes(globals())` before the texts; `LANES.scene_tail()` in
`scene()`; `LANES.task_kw(kw)` in `prod()` and `code_task()`; `LANES.shot_row(s, e)` in `norm_contracts()` beside
`protect`; `LANES.contract(con, cc, note)` in `hand_over()`; `LANES.printed(plan)` and `over.get(...)` in
`stage_film()`; in `main()` `LANES.sequence()` at the top, `LANES.ask(sh)` after the shots, `LANES.begin(fx)`
before the farm. `drivers/film.py` (8 lines): `film_cfg`, `film_row`, `show_tail`, `scene_cfg`, `clip`, `film_start`,
`film_licences`. All logic is in `lanerun.py`; `tests/more/gfx_off.py` counts these lines.

## Records

- `RUN/lanes/record.json`: what was asked, each shot's state (`asked`, `kept`, `plain` with the reason), the
  votes, the findings of the checks, and `notes` for everything that went wrong.
- `RUN/lanes/kept.json`: the shots whose graphics go into the clip, with the folder of their frames.
- `RUN/hand/LICENCES.md`: what the sessions of this scene may use from outside, with the licences.
- `RUN/lanes/LICENCES.json` and the film's `film/LICENCES.json`: what of the lanes is in the pictures, under
  which licence, and `before_release`: one sentence for each thing that stands against a public release.
- `FILM_RUN/lanes/archive.json`: how the archive pack was made and checked.

## What must lie on disk

- `assets/tools/chrome-headless-shell/chrome-headless-shell` (design): the browser that paints. Without it use
  `design_route: "blender"` for sequences; graphics on the picture cannot be painted and every shot stays plain.
- `assets/fonts/` (design): font files, each with its licence text.
- `assets/mocap/MANIFEST.json` and `actions.json` (people): the clips with their licence record, baked with
  `kit/people/library.py bake`. The CMU licence text was read from an archived copy and is marked to be read
  again before any public release; the film must carry the acknowledgment sentence of the manifest.

## Limits

- Extra frames before and after a shot are not printed: a shot whose graphics were kept has none in the cut.
- A scene whose farm rendered only chosen frames (`farm_frames`) cuts no clip and prints nothing.
- The people kit is for the distance and the middle distance: a figure may stand up to an eighth of the frame
  height. Close hands, faces and bodies are outside it.
