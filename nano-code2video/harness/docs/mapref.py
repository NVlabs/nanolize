# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Regenerate the program index without importing any harness program."""
import argparse
import ast
import os
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The folders of the programs and of the modules that are only imported, read from the text of c2vtree.py: no harness
# program is imported here.
GROUPS = next(ast.literal_eval(n.value) for n in ast.parse((ROOT / 'c2vtree.py').read_text()).body
              if isinstance(n, ast.Assign) and [getattr(t, 'id', None) for t in n.targets] == ['GROUPS'])

# Supply only the human part here. File membership, line counts and both kinds
# of reference are checked against the tree even when updating the document.
PROGRAMS = """
# Scene scheduler and sessions
sched.py Run one scene from brief through elections, locks, farm and clip
common/lib.py Own the lease, journal stages, prepare sessions, queue tasks and count ballots
siteconf.py Read and check the site settings of this cluster
common/ask.py Deliver pictures to judges and check the receipt
common/evidence.py Admit a task result and verify the files behind its claims
stages/spare.py Decide which questions can still change an election
drivers/take.py Budget, review and approve a long take and repeat its locks
common/flow.py Give a lock its proof queue, start locks at hand-in and look at a repair before its reel
drivers/relock.py Repeat one clock-expired lock on its original inputs and record who asked
stages/carry.py Take the folders a solo author's modules read into the set with the modules
stages/cuts.py Record what of a lead's plan was not taken as written
common/failure.py Keep why a task failed where the scheduler reads it
stages/kits.py Match optional kit declarations to roles and contracts
stages/camkind.py Route a camera choice to the build, lock and finish
stages/surfaceview.py Ask for set measurements and give their findings to the builder in round two
stages/assetledger.py Connect elected shot reports to farm frame receipts
stages/materialbank.py Answer each package’s request from the licensed library
stages/scout.py Match library thumbnails to each package and collect the builder’s decisions
stages/courseuse.py Hand a shared route from the simulation to builders

# Film and edit
drivers/film.py Run the show plan, release scenes, edit the cut and judge joins
filmwork/timeline.py Check planned moments against scene and cut timing
filmwork/beats.py Measure a beat grid and align cuts to it
filmwork/editsafe.py Preserve edit sources and arrange alternate shot readings
tools/recut.py Repeat the cut of a delivered film
tools/recut_job.sh Run a recut on a compute node
tools/addmusic.py Mix new music into a finished cut without recoding the picture
tools/addmusic_job.sh Run the music mix on a compute node

# Production lanes
lanework/lanes.py Describe optional graphics, archive and people contracts
lanework/lanerun.py Schedule these lanes, including a whole design sequence
lanework/figureplan.py Check the plan of each human figure at the hand-over and in a revision
lanework/simlane.py Select, reproduce and freeze simulation data
lanework/motionrank.py Rank reproducible simulations on the blockout before the data is frozen
lanework/mediumlane.py Bake a declared gas, liquid or spray of grains, review its coarse motion and pin the result
lanework/soundlane.py Build and select sound against the locked picture
lanework/lookfarm.py Apply the look to farm frames and recover interrupted swaps

# Review and quality checks
checks/animatic.py Arrange a preview and a cold reading of the plan
checks/pilots.py Run shadow ballots, target probes, close looks and motion checks
checks/versions.py Make a hard package in several independent versions and choose one blind
checks/looked.py Give the coverage of a bounded check one form
checks/realcheck.py Compare frames with reference photographs and report findings
checks/frametiles.py Read every part of the elected frame at full size
checks/photofloor.py Calibrate the photographic reading of winners and their repairs
checks/closure.py Triage findings, check repairs and close the ledger
checks/owner.py Name the owner of a finding, scope packages to shots and bound the owner rounds
checks/owner_stage.py Reopen a set package for its owner between the election and the shot fixes
checks/owner_review.py Name the cause of each finding on an elected lock, freeze its question and change the method
checks/owner_views.py Keep the frames and crop of a finding and show its seats the same view on both locks
checks/owner_guard.py Say why a repair cannot use a build that lost a package or a pass
checks/compose.py Read the declared relations of a scene and have every assembled version measured against its parent
checks/compose_report.py Join the shard measurements of a version and write its findings to the ledger
drivers/proofrun.py Specify, launch and collect the proof of motion from data
tools/proofrun_job.sh Run a motion proof separately on a CPU node
checks/qcheck.py Ask the kit to check the rendered scene and collect its answer
checks/qcsort.py Match picture and sound findings against planned events
checks/timejudge.py Render each shot version in motion, judge its planned phases and read the same measures on the farm pictures
checks/qcact.py Read scene and film checks, repeat frames and write repair orders

# Delivery and revision
filmwork/deliver.py Retry final steps and record what was delivered or left out
filmwork/master.py Join sound, encode masters and check the decoded result
filmwork/masterpeak.py Measure true peaks and loudness after encoding
drivers/adopt.py Inspect and carry forward the source of a continued scene
filmwork/revise.py Apply notes to a delivered scene and decide which versions survive
filmwork/lessnote.py Tell a reduction that was asked for from a loss
filmwork/revfilm.py Plan a film revision, carry scenes forward and rebuild the cut
filmwork/change_recut.py Choose the moments a revision's film comparison shows and account for the changes on its sheets
drivers/variant.py Build, lock, render and compare another view of a finished scene
node/variant_job.sh Start a node for a single variant
redo.py Archive a scene from a chosen stage and restore its inputs
drivers/second.py Choose a locked version of a shot for a second farm and cut beside the original run

# Pool and nodes
tools/launch.sh Freeze an install, register runs and operate a pool
tools/job.sh Submit a job script with the site's account and partitions
pool/profiles.py Expand a production profile into the settings of a scene or a film
pool/mkrun.py Validate settings and create, pin and register a run
pool/release.py Identify programs, kit files and proof files by their content
pool/supply.py Order and release nodes from demand and measured queue times
node/head.sh Start the node agent at the chosen install
node/agent.py Host schedulers, claim tasks, supervise attempts and start workers
node/passfit.py Decide whether a further pass of a session fits the time its task has left
node/idle.py Decide when a node can return idle capacity
node/hold.py Manage account holds, probes and clock adjustments
node/horizon.py Compare the known end of a login with the sessions of the stages to come
gate.py Record a blocked run and release it on resume
restart.sh Advance a scheduler lease to restart a run
node/homes.py Allocate and count session homes
pool/morehomes.py Add session homes to an existing run
node/mkchome.py Prepare the configuration folder for one session
pool/prepare.sh Prepare a run with the earlier home layout
node/box.sh Mount the working files, tools and kit for one sandboxed task
node/box2.sh Provide the alternate sandbox without the asset library
tools/drystart.py Check what the pool rehearsal left on disk
tools/drystart_job.sh Rehearse a pool start with stand-in sessions
tools/library_fetch.py Fetch, convert and index material in the asset library

# Frame farm
common/farmfit.py Decide whether a chunk of farm work fits the time its taker has left
common/fq.py Claim, publish, duplicate and recover chunks of frames
common/farmprice.py Estimate frame costs and revise forecasts from worker receipts
node/pworker.py Load locked shots in Blender, render chunks and publish frames
node/farmjanitor.py Return abandoned chunks across the open farms of a pool
stages/ahead.py Render the elected files during repairs and bring their verified frames into the final farm

# Records and reports
records.py Keep the production event log and summarize activity
report.py Summarize tasks and timing for one run
poolreport.py Account for nodes and GPU use across runs
usage.py Attribute model use to sessions and attempts
pool/notify.py Collect progress and alarms for the owner
configref.py Find configuration readers and check the settings reference
common/fileio.py Hold the JSON readers, writers and digests that several programs use under their own names
common/runnames.py List the role, driver and stage names that more than one program needs
c2vtree.py Name the folders of the modules that are only imported and have them found at the place of the install root
docs/mapref.py Check the program inventory and link the policy comparisons to their definitions

# Trials and experiments
trials/start.sh Prepare and optionally start the short trials
trials/baseline_make.py Extract a per-role cost baseline from an archived scene
trials/estimate.py Estimate a trial from its configuration and baseline
examples/site.sh Give the launchers of the examples the site values they submit with
examples/smoke/start.sh Submit the smoke example: one scene with stand-in sessions on a CPU node
examples/smoke/job.sh Run one scene with stand-in sessions from its lead to its film on one node
examples/minimal/start.sh Prepare and optionally start the minimal film on one node of four GPUs
examples/minimal/dry.sh Submit the minimal config with stand-in sessions on one GPU
node/bench.sh Execute scripts put on a compute node's work queue
drivers/hero.py Run a close-shot comparison with different kits
hero/herobuild.py Build a submitted close shot and render checks
pool/mkbare.sh Prepare a reduced kit for a comparison
drivers/compare.py Ask for blind comparisons of completed runs
drivers/dnexp.py Compare sampling and denoising choices on locked shots
node/dnexp_job.py Render a test frame with the chosen sampling settings
drivers/relook.py Compare new lighting and lens finishes on locked shots
node/relook_job.py Save a copy of a shot with its finish changed
drivers/refonly.py Build a reference pack for reuse across runs

# Kit build and lock
kit/build.py Assemble a shot from handover files and render previews
kit/samehash.py Start the build again with a fixed string hash so the same code builds the same scene
kit/sets/build.py Assemble a shot that uses named settings
kit/sets/settings.py Read and apply a scene's named settings
kit/cuda_setup.py Select CUDA devices for headless Cycles
kit/setstats.py Count the contents of a set by package
kit/texels.py Measure image texels per pixel through the set camera
kit/texturecheck.py Locate bare or repeating areas within each visible package
kit/setview.py Render a set through each camera with detail crops
kit/strip.py Sample movement in a saved set
kit/shotcheck.py Time the saved shot, set its limits and render lock evidence
kit/dark.py Tell a picture that is dark on purpose from a failed render
kit/presence.py Read a presence rule over the whole shot for the lock
kit/receipt.py Write the receipt of a step that stops at a limit
kit/shutter.py Decide the motion blur stored in each shot
kit/idpass.py Measure visible objects in an ID render
kit/reel.py Plan evidence and make the small film of a long take
kit/lockqueue.py Share the pictures of one lock with idle farm workers and join them by receipt
kit/compose_warn.py Collect the warnings of kits and modules by package for the build report
kit/compose_feasible.py Try reach, room between holds and the transfer path on a declared layout
kit/compose_geometry.py Measure clearance and crossing depth between meshes on the CPU
kit/compose_scan.py Compare the evaluated parts of two saved scenes on every frame of a shard
kit/herocheck.py Render proofs of a saved experimental close shot
kit/closure_frames.py Render frames for the review of a change
kit/meshview.py Show the mesh of a saved shot through its own camera
kit/samecam.py Compare camera readings across versions
kit/fake.py Supply stand-in session outputs during tests
kit/timeleft Print time remaining from the task deadline

# Kit camera and look
kit/assetuse.py Check packed images and model declarations in a reopened shot
kit/supplied.py Use a library receipt or record the declared fallback
kit/stock.py Read the scale and source of a library item
kit/assets.py Load photographed materials, environment light and models
kit/craft.py Build surfaces, details and effects for a shot
kit/filmlook.py Set atmosphere, optical effects and sampling
kit/lookpass.py Render a different finish of a locked file
kit/lensfilm/lensfilm.py Apply lens and film effects to linear frames
kit/camlike.py Configure and measure small camera optics and response
kit/cammount.py Move a camera relative to its mount
kit/tremble.py Bake seeded irregular motion into an object
kit/track.py Project points of the scene onto the screen
kit/burst.py Render consecutive frames and measure their movement
kit/motionview.py Show and measure fast movement in a burst
kit/photostats.py Measure visual differences between frames and photographs

# Kit motion and sound
kit/timepreview.py Render the saved shot as a delivery strip beside sharp stills of the same moments
kit/timeaudit.py Measure in time the pictures of one lock or the admitted pictures of a whole farm
kit/phasecheck.py Measure each planned phase of a process in the pictures
kit/motiondraft.py Draw what a simulation candidate does through the lead's camera
kit/sim.py Simulate motion and bake the result into the scene
kit/channels.py Read, check and sample motion data
kit/medium/__init__.py Check a declared medium and name its cache by the digest of its manifest
kit/medium/bake.py Run one requested bake on the CPU and write its manifest and motion strip
kit/medium/flow.py Solve a gas or a pouring liquid in a fresh Blender
kit/medium/grains.py Throw ballistic grains and keep their keys in the shot
kit/medium/play.py Play a pinned bake in a build, a lock and on the farm with scripts off
kit/medium/probe.py Measure named media and render one place on consecutive frames for a close look
kit/medium/visibility.py Measure what a volume adds to the picture before the ID render
kit/proofs.py Check a simulation program and its agreement with the picture
kit/prooftrack.py Compare projected movement in the data and saved shot
kit/telemetry.py Draw plots and a film of changing measurements
kit/foley.py Check the licence pack and compare event recordings with synthesis
kit/soundcheck.py Measure and check the scene soundtrack
kit/soundgrain.py Synthesize many impacts from event tables
kit/soundsheet.py Turn the sound into pictures for review

# Kit environments and interiors
kit/course.py Describe one route over shared ground
kit/paving.py Build paved and unpaved ground
kit/wet.py Model water on surfaces, on glass and in the air
kit/sky.py Build skies, cloud layers, oceans and orbital views
kit/lensing.py Compute a gravitationally lensed sky
kit/flora/__init__.py Introduce the planting and vegetation modules
kit/flora/scatter.py Place vegetation along the camera path
kit/flora/trees.py Construct individual trees
kit/flora/under.py Build undergrowth, litter and ground cover
kit/flora/wind.py Animate planted geometry in the saved scene
kit/fitout/__init__.py Introduce the detail modules for working interiors
kit/fitout/panels.py Build labelled controls and data-driven displays
kit/fitout/parts.py Build manufactured fittings and hardware
kit/fitout/wear.py Shade working surfaces and traces of use

# Kit figures and contact
kit/operate/__init__.py Expose the seated figure and its motion plan
kit/operate/body.py Solve body proportions, joints and reaches
kit/operate/plan.py Plan timed movements between targets
kit/operate/forms.py Generate mesh forms and weights for the figure
kit/operate/surface.py Shade clothing and equipment
kit/operate/build.py Assemble and animate the seated figure in Blender
kit/operate/look.py Inspect a seated figure at a test station
kit/operate/feasible.py Test a seated reach, its clearance and the way between holds at several statures
kit/closeup/__init__.py Introduce the shared hand and performance layers
kit/closeup/hand.py Solve hand poses and grips
kit/closeup/build.py Build and rig the hand in Blender
kit/closeup/skin.py Compute skin detail maps
kit/closeup/contact.py Pin a rig point to a moving target and measure slip
kit/closeup/perform.py Layer small movements onto a performance
kit/closeup/seen.py Measure the hand from the viewer's position
kit/closeup/look.py Render a grip in a small test studio
kit/closeup/extract.py Extract the hand and forearm library mesh
kit/people/people.py Place and check figures requested by the scene contract
kit/people/figures.py Build moving figures for middle and far views
kit/people/mocap.py Retarget motion capture and lock planted feet
kit/people/library.py Prepare a library of motion clips
kit/people/routing.py Route a figure by size, visible detail and action to the stack that can show it
kit/people/dressed.py Fit a dressed adult with posed hands to the capture rig
kit/people/prepare.py Prepare the body and clothes of the dressed adult from their CC0 sources
kit/people/measure.py Measure posture, motion and foot slip of a saved figure on every frame
kit/people/review.py Crop a figure at native size through an event and tally blind readings

# Kit graphics and archive
kit/archive/archive.py Catalogue outside files and their permitted uses
kit/archive/blendcheck.py Check outside files referenced by a saved scene
kit/graphic/seq.py Check and render a designed sequence
kit/graphic/capture.py Capture browser pages frame by frame
kit/graphic/facts.py Check displayed names and numbers against declared facts
kit/graphic/fonts.py Check font identities and glyph coverage
kit/graphic/gfxlib.py Locate drawing tools and handle graphics files
kit/graphic/page/index.html Load the design canvas and scripts
kit/graphic/page/frame.js Supply timing, text and layout helpers to a design
kit/graphic/page/shots.js Provide the drawing functions replaced by a design
kit/onpicture/onpic.py Lay labels and captions over rendered shots
kit/onpicture/track.py Track anchor points in the saved file
kit/onpicture/page/index.html Load the transparent overlay canvas
kit/onpicture/page/overlay.js Paint the computed layout for one frame

# Kit plan and picture checks
kit/animatic/build.py Preview shot timing and framing with neutral blocks
kit/animatic/draw.py Rasterize shapes, text and PNG files for the preview
kit/animatic/measure.py Measure what the plan predicts about the framing
kit/pilots/probe.py Check where named things are visible in a locked shot
kit/pilots/motion.py Measure movement in the final render
kit/qc/qc.py Check a shot, a rendered scene or a cut film
kit/qc/qc_media.py Read pictures and sound through ffmpeg
kit/qc/temporal.py Scan adjacent frames of a shot for exposure reversals, regional flicker and pops
kit/qc/qc_picture.py Measure picture defects and changes across frames
kit/qc/qc_sound.py Measure levels, gaps and jumps in the soundtrack
kit/qc/qc_sheet.py Assemble a sheet of findings with nearby frames
kit/qc/again.py Render selected farm frames again

# Release tooling
tools/release/snapshot.py Make a one-commit release snapshot of a commit, with its manifest and map row
tools/release/scan.py Look through a snapshot for what must not be published
tools/release/verify_snapshot.sh Check a fresh clone of a snapshot against its manifest
tools/release/selftest.py Test the release tools in a temporary folder
tools/release/pathlist.py Read the path patterns of the release lists
"""

INTRO = """# Program map

Start at [tools/launch.sh](../tools/launch.sh) for a pool. [supply.py](../pool/supply.py) orders nodes and
[agent.py](../node/agent.py) starts the driver named in each run's `sched.json`. Follow
[film.py](../drivers/film.py) for scene order and the cut, [sched.py](../sched.py) for one scene,
[lib.py](../common/lib.py) for tasks and [fq.py](../common/fq.py) for frames.
The [namespace declaration](../tests/more/core_api.py) lists the callbacks and state each reader takes
from the scene and film drivers.

See also [farm chunks and progress](#farm-chunks-and-progress), [run state](#run-state) and
[work beside a stage](#work-beside-a-stage). Each comparison links to the code that makes the decision.

Run `python3 docs/mapref.py` to check this file or add `--update` to regenerate it.
Edit the group and one-line description in [mapref.py](mapref.py) when adding a program.

Each heading groups related programs. **Lines** counts source lines including comments and blanks.
**Imported by** follows Python import statements, including local and relative imports. A short
import from a kit subfolder can also match by a unique module suffix.
**Named by** finds literal filenames in other programs, Markdown and JSON, including comments and commands.
It omits the map itself, tests and unresolved ambiguous names. A mention can be an example
or a file supplied by a session, such as `motion.py` in a set.
Neither column follows computed paths, runtime imports or the contents of a run.
"""

# Link a policy to the definition that implements it, even when line numbers move.
POLICIES = """
## Where similar code makes different decisions

### Farm chunks and progress

[[farmprice.chunk_frames]] gives the four places below `int(max(2, min(8, round(200 / max(seconds, 1)))))` frames per chunk.
The last chunk can be shorter. Two places estimate work and two put it on a queue.

| Where | Seconds per frame | What the result controls |
|---|---|---|
| [[sched.farm_layout]] | Group `expect_s` | First chunk and count for the price book. Picks replace the span. Adopted groups need no chunks. |
| [[sched.stage_farm]] | Group `expect_s` | Writes selected or consecutive frame IDs to `todo/`. Counts adopted frames without queuing them. Extra frames go together in one `late/` chunk per shot. |
| [[take.price]] | Lock mean, scaled if a finish was timed | Caps the number of cold workers by the number of chunks before adding first-render cost. Writes no chunks. |
| [[relook.stage_farm]] | Source group's `expect_s` | Queues the same picks for every configured arm and shot. |

[[variant.farm_queue]] instead uses `round(240 / expect_s)` bounded to 2–24 frames.
It takes explicit frame lists and stages the queue in a pending directory. The three drivers poll
every five seconds and check frame evidence before normal close.

- The scene revises prices from receipts and persists progress in `progress.json`. It fails after
  30 minutes without progress with workers, or four hours without a change in returned frame count.
- [[variant.stage_farm]] keeps its opening price and the 30-minute stall rule. Its four-hour clock
  measures time **without workers** (`no_worker_since`). If enough GPUs refuse one frame
  and its receipt is still missing, the variant farm closes. Both drivers return dead claims when no workers remain.
- The relook waits for the receipt count without its own repricing, claim recovery or stall limit.

[[sched.check_plan]] checks the source files and frame selection when resuming a farm.
It calls [[revise.Revise.check_plan]] for adopted shots. The similarly named [[revfilm.check_plan]]
reads the director's proposed changes to a film.

### Run state

| Question | Readers and differences |
|---|---|
| Which runs belong to the pool? | [[idle.listed]] and [[agent.runs]] include the pool itself if it has a queue, then distinct queued paths by line. The agent also verifies releases. [[supply.Pool.runs]] checks listed queues and verifies active ones. [[records.live_runs]] filters the list by stop and failure. [[farmjanitor.runs]], [[fq.Queue.waiting_elsewhere]] and [[notify.Notifier.runs]] split on whitespace without requiring a queue. The notifier deduplicates. |
| Can work start? | [[idle.ended]] (which `agent.py` and `supply.py` use under the name `ended`) and [[idle.starting]] exclude a run with any of `stop.flag`, `failed.flag` or `blocked.json`. [[supply.blocked]] distinguishes a block alone so the supply can stay up without ordering nodes. [[idle.run_view]] calls this `waits`, which [[idle.keep]] treats as a reason to retain capacity. An idle agent can still exit when all runs count as ended. |
| Is the run still visible? | [[records.live_runs]], [[farmjanitor.sweep]], [[fq.Queue.waiting_elsewhere]] and the initial list in [[notify.Notifier.tick]] exclude stop and failure but allow a block. [[notify.Notifier.look]] reads the reason separately. [[poolreport.run_numbers]] calls a blocked-only run running. |
| Is a restart safe? | [[redo.main]] and [[take.relock]] accept any of the three markers for their lease check. Without one they check for a heartbeat in the last minute. [[agent.host]] uses 45 seconds to take over. [[film.in_work]] gives a watched scene with lease history five minutes, also considering `hb.gone`. |
| Can the film use it? | For required scenes [[film.stage_scenes]] consults [[film.problem]] before accepting stop. Missing config, failure, holds and evidence failures matter. [[revfilm.Revision.check_kept]] checks copied evidence and hold markers. [[variant.left]] checks failure, staleness, waiting and delivery problems before marking a stopped variant done. It also requires the outputs. |

A missing or unreadable state file can also mean different things to different readers.

| Result | Readers |
|---|---|
| Caller's default on any exception | [[fileio.read_json]] under the names `lib.read_json`, `agent.read_json`, `animatic.read`, `closure.read`, `lanerun.read`, `pilots.read` and `deliver._read`. [[fileio.read_json_p]], the same with the keyword `p`, under the names `records.rj`, `poolreport.rj`, `report.rj`, `redo.rj` and `supply.rj`. [[usage.rj]] keeps a copy of its own. |
| Caller's default on I/O or value errors | [[fileio.read_json_io]] under the names `revfilm.rj` and `notify.read`. [[fileio.read_json_io_p]], the same with the keyword `p`, under the names `adopt.rj`, `editsafe.rj`, `realcheck.read` and `variant.read`. |
| `None` on I/O or value errors | [[fileio.read_json_none]] under the names `idle._json`, `lookfarm._read`, `proofrun._read`, `qcact._read` and `qcheck._read`. |
| Also reject valid JSON of the wrong type | [[fileio.read_json_dict]] under the names `gate.read` and `soundlane.read` requires a dictionary or returns `None`. [[farmprice.read]] falls back to an empty dictionary. |
| Tolerate absence only | [[editsafe.saved]] lets other errors propagate. |

### Work beside a stage

Follow [[sched.main]] for the order. The scene uses three ways to start and collect side tasks.
A task can still affect the delivered result or stop the run.

| Hook | Starts and collects | When the result matters |
|---|---|---|
| Advisory call through [[sched.aside]] | [[animatic.begin]] and [[animatic.collect]] | Freezes the plan readers available at each stage in `plan/state.json` without waiting. The film uses `film_poll` and `film_collect`. |
| Advisory call | [[pilots.close_begin]], [[pilots.close_look]] and [[pilots.finish]] | Polls beside voting. Freezes fix notes by `pilot_close_wait_min` from the earliest start. Later looks and the separately bounded motion check feed `pilots.json`. |
| Explicit task callback | [[qcheck.begin]] and [[qcheck.collect]] | Starts the frame check after the look. Collection updates the film stage without waiting. A late result leaves no new `qc/scene.json`. |
| Explicit task callback | [[proofrun.begin]] and [[proofrun.collect]] | Starts the data proof after any frame replacements. Records late or missing work in `proof/state.json` without waiting. |
| Explicit task and wait callbacks | [[lookfarm.apply]] and [[lookfarm.more]] | Waits for the finish before encoding. Ordinary failure can keep plain frames. A required camera pass can block. Later extra frames get the same look. |
| Driver namespace | [[lanerun.Lanes.begin]], [[lanerun.Lanes.collect]] and [[lanerun.Lanes.printed]] | Checks and designs start beside the farm. Check retries have their own wait. Designs and prints share `gfx_wait_min`, then a separate vote can decide whether to use them. |
| Driver namespace | [[soundlane.Sound.begin]], [[soundlane.Sound.step]] and [[soundlane.Sound.settle]] | Advances during farm and look polls. The first farm close normally starts the wait, with grace for results. `must` can block a silent delivery. |
| Driver namespace | [[realcheck.Real.beside]], [[realcheck.Real.poll]] and [[realcheck.Real.end]] | Polls alongside deciding judges. Reports what has arrived in `reports/real.json` without waiting for final votes. |
| Driver namespace | [[closure.Closure.triage]], [[closure.Closure.rounds]] and [[closure.Closure.end]] | Bounds triage before fixes and at the end. Keeps `findings.json`. Acting mode can add repairs or reject changes. |
| Driver namespace | [[qcact.Scene.early]], [[qcact.Scene.farm]] and [[qcact.Scene.late]] | Bounds preview and farm checks from handout. Acting mode can replace and recheck frames in `6b-qc`. Late reading only reports. [[qcact.film]] uses the film driver's plans for repair orders. |
"""

SUFFIXES = {'.py', '.sh', '.js', '.html'}
MENTION = re.compile(r'(?<![\w.-])(?:[\w.-]+/)*(?:[\w.-]+\.(?:py|sh|js|html)|timeleft)(?![\w-])')


def inventory():
    groups = {}
    for line in PROGRAMS.strip().splitlines():
        if line.startswith('# '):
            group = groups[line[2:]] = {}
        elif line:
            name, what = line.split(' ', 1)
            if Path(name) in group:
                raise SystemExit('Repeated program in docs/mapref.py: ' + name)
            group[Path(name)] = what
    return groups


def sources():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__') and not (Path(folder) == ROOT and d == 'tests')]
        for name in files:
            path = Path(folder) / name
            p = path.relative_to(ROOT)
            if str(p) not in ('docs/MAP.md', 'RELEASE_MANIFEST.json') and (p.suffix in SUFFIXES | {'.md', '.json'} or name == 'timeleft'):
                yield p, path.read_text(encoding='utf-8')


def imports(path, text, modules):
    """The sandbox sees the kit. Its own submitted modules can share a driver name."""
    def resolve(name, level=0):
        part = Path(*name.split('.'))
        if level:
            return modules.get(path.parents[level - 1] / part)
        kit = Path('kit')
        scope = kit if path.parts[0] in ('kit', 'hero') else Path('.')
        for folder in (path.parent, scope) + (tuple(map(Path, GROUPS)) if scope == Path('.') else ()):
            if folder / part in modules:
                return modules[folder / part]
        # Some callers put a kit subfolder on sys.path just before importing.
        matches = [p for m, p in modules.items() if m.parts[-len(part.parts):] == part.parts and m.is_relative_to(scope)]
        if len(matches) == 1:
            return matches[0]

    for node in ast.walk(ast.parse(text, filename=str(path))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield resolve(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                yield resolve(node.module, node.level)
            for alias in node.names:
                name = (node.module + '.' if node.module else '') + alias.name
                yield resolve(name, node.level)


def references(programs, texts):
    modules, paths = {}, defaultdict(set)
    for p in programs:
        if p.suffix == '.py':
            modules[p.parent if p.name == '__init__.py' else p.with_suffix('')] = p
        for i in range(len(p.parts)):
            paths[Path(*p.parts[i:])].add(p)
    imported, named = defaultdict(set), defaultdict(set)
    for src, text in texts.items():
        if src.suffix == '.py':
            for p in imports(src, text, modules):
                if p and src != p:
                    imported[p].add(src)
        if src == Path('docs/mapref.py'):
            continue  # Its inventory would give every program a spurious mention.
        for mention in set(MENTION.findall(text)):
            path = Path(mention)
            while path not in paths and len(path.parts) > 1:
                path = Path(*path.parts[1:])
            matches = paths.get(path, ())
            home = Path('.') if src.parts[0] in GROUPS else src.parent     # the root and the group folders are one neighbourhood
            near = [p for p in [home / mention] + [Path(g) / mention for g in GROUPS if home == Path('.')] if p in matches]
            if len(matches) == 1:
                target, = matches
            elif near:
                target = near[0]
            else:
                nearby = [p for p in matches if p.is_relative_to(home)]
                if len(nearby) != 1:
                    continue
                target, = nearby
            if target != src:
                named[target].add(src)
    return imported, named


def links(paths):
    return ', '.join('[%s](../%s)' % (p, p) for p in sorted(paths)) or '–'


def policy_links(texts):
    modules = {}

    def link(match):
        name = match[1]
        module, *parts = name.split('.')
        path = next((p for p in [Path(g) / (module + '.py') for g in GROUPS] if p in texts), Path(module + '.py'))
        if path not in modules:
            modules[path] = ast.parse(texts[path], filename=str(path))
        node = modules[path]
        for part in parts:
            node = next((n for n in node.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == part), None)
            if not node:
                raise SystemExit('Policy points to a missing definition: ' + name)
        return '[%s](../%s#L%d)' % (name, path, node.lineno)

    return re.sub(r'\[\[([\w.]+)\]\]', link, POLICIES)


def render():
    groups = inventory()
    texts = dict(sources())
    files = {p for p in texts if p.suffix in SUFFIXES or p.name == 'timeleft'}
    listed = [p for group in groups.values() for p in group]
    if files != set(listed) or len(files) != len(listed):
        raise SystemExit('Check PROGRAMS in docs/mapref.py. Missing %s. Removed or repeated %s.' %
                         (sorted(map(str, files - set(listed))), sorted(str(p) for p in listed if p not in files or listed.count(p) > 1)))
    imported, named = references(files, texts)
    lines = [INTRO, '## %d programs' % len(files), '']
    for group, rows in groups.items():
        lines.append('- [%s](#%s) (%d)' % (group, group.lower().replace(' ', '-'), len(rows)))
    for group, rows in groups.items():
        lines += ['', '## ' + group, '', '| File | Responsibility | Lines | Imported by | Named by |', '|---|---|---:|---|---|']
        for p, desc in rows.items():
            lines.append('| %s | %s | %d | %s | %s |' % (links([p]), desc, len(texts[p].splitlines()), links(imported[p]), links(named[p])))
    return '\n'.join(lines) + '\n' + policy_links(texts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update', action='store_true', help='rewrite docs/MAP.md')
    args = parser.parse_args()
    doc = ROOT / 'docs/MAP.md'
    data = render().encode()
    if args.update:
        doc.write_bytes(data)
    elif not doc.exists() or doc.read_bytes() != data:
        parser.error('docs/MAP.md is out of date. Run python3 docs/mapref.py --update')
    print('docs/MAP.md agrees with the programs')
