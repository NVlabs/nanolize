# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A real product job of the sample film for tests: four units in two layers and an author that is a script.

``FilmJob`` (a test case without tests, skipped where the sample cannot be rendered) submits the sample film
(docs/examples/product_video) as a product job whose manifest gives it four units: the shared header and the
driver in the first layer, the two scenes, which depend on the header, in the second. Its author is a
script that does what a test wrote down for the unit and the role of each call. ``start`` makes the job,
``frozen`` takes it through its freeze and its first candidate, ``play`` lets the job's strategy choose the
steps and takes each with the job's own tool.
"""
import json
import sys
from unittest.mock import patch

import product_sample as sample
import test_product_reference as reference
from nanolize import execution, strategies
from nanolize.job_tools import begin_session, invoke, ledger, read_state
from nanolize.strategies import product

# The author of the sample film's job: a script that does what the test wrote down for the unit and the role of
# its call (``SCRIPT``: {unit: {role: [what the first call does, the second, ...]}}; the last entry repeats). A
# call for a group of repeated passages is written down under the group's id.
AUTHOR = """from pathlib import Path
import json, sys
root, control = map(Path, sys.argv[1:3]); prompt = sys.stdin.read()
feedback = json.loads((control / 'feedback.json').read_text())
passages = feedback['product'].get('passages') or {}
unit, role = passages.get('id') or feedback['product']['unit']['ids'][0], feedback['controller_request']['role']
count = Path(STATE) / (unit + '-' + role)
with count.open('a') as stream: stream.write('x')
plan = SCRIPT.get(unit, {}).get(role, [])
action = plan[min(len(count.read_text()), len(plan)) - 1] if plan else 'nothing'
seen = Path(STATE) / (unit + '-' + role + '-' + str(len(count.read_text())) + '.json')
seen.write_text(json.dumps(feedback))
seen.with_suffix('.prompt').write_text(prompt)
def edit(name, old, new):
    text = (root / name).read_text()
    assert text.count(old) == 1, (name, old)
    (root / name).write_text(text.replace(old, new))
def cut(name, first, last):
    text = (root / name).read_text()
    (root / name).write_text(text[:text.index(first)] + text[text.index(last):])
def stored():
    # Thirty-two thousand bytes that nothing computes, written with sixteen letters in words of sixty.
    import hashlib
    letters = ''.join(chr(97 + (b >> 4)) + chr(97 + (b & 15)) for i in range(1000) for b in hashlib.sha256(str(i).encode()).digest())
    return 'static const char *stored[] = {\\n' + ''.join('"' + letters[i:i + 60] + '",\\n' for i in range(0, len(letters), 60)) + '};\\n'
def share(change=None):
    # The group's repeated passage, moved into the group's new file and included where it stood (one passage a file).
    new = root / passages['file']
    for number, found in enumerate(passages['passages']):
        lines = (root / found['file']).read_text().splitlines(keepends=True)
        text = ''.join(lines[found['first'] - 1:found['last']])
        if number == 0: new.write_text(change(text) if change else text)
        (root / found['file']).write_text(''.join(lines[:found['first'] - 1]) + '#include "' + new.name + '"\\n' + ''.join(lines[found['last']:]))
for step in action.split():
    if step == 'share': share()
    if step == 'share_wrong': share(lambda text: text.replace('f / FPS', 'f / FPS + 0.5'))
    if step == 'share_stored': share(lambda text: text + stored())
    if step == 'share_fix': edit(passages['file'], 'f / FPS + 0.5', 'f / FPS')
    if step == 'share_table':
        # The table of numbers that every file of the group ends with, moved into the group's new file.
        for found in sorted({found['file'] for found in passages['passages']}):
            held = (root / found).read_text()
            start = held.index('static const unsigned char frame[] = {')
            (root / passages['file']).write_text(held[start:])
            (root / found).write_text(held[:start] + '#include "' + Path(passages['file']).name + '"\\n')
    if step == 'note_shared': (root / 'src/shared_1.inc').write_text((root / 'src/shared_1.inc').read_text() + '/* looked again */\\n')
    if step == 'store': (root / 'src/scene_a_frames.h').write_text(stored())
    if step == 'exec_b': (root / 'src/scene_b.c').chmod(0o755)
    if step == 'parts_change': (root / 'src/scene_a_parts.h').write_text('static int parts(void) { return 2; }\\n')
    if step == 'ease': cut('src/common.h', '/* An easing curve', '#endif')
    if step == 'header_a': cut('src/scene_a.c', '/* Scene A', '#include')
    if step == 'header_b': cut('src/scene_b.c', '/*', '#include')
    if step == 'wrong': edit('src/scene_b.c', 'sin(40.0 * r - 3.0 * t)', 'sin(41.0 * r - 3.0 * t)')
    if step == 'fix': edit('src/scene_b.c', 'sin(41.0 * r - 3.0 * t)', 'sin(40.0 * r - 3.0 * t)')
    if step == 'note': (root / 'src/scene_b.c').write_text((root / 'src/scene_b.c').read_text() + '/* looked again */\\n')
    if step == 'parts_a': (root / 'src/scene_a_parts.h').write_text('static int parts(void) { return 1; }\\n')
    if step == 'drop_b': (root / 'src/scene_b.c').unlink()
    if step == 'touch_b': edit('src/scene_b.c', 'int main(int argc, char **argv) {', 'int main(int argc, char **argv) { /* a */')
    if step == 'png': (root / 'src/frame.png').write_bytes(bytes([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13]))
"""
FILM_UNITS = [
    {"id": "product", "label": "The film", "parent": None, "required": True},
    {"id": "unit-shared", "label": "Shared", "parent": "product", "paths": ["src/common.h"]},
    {"id": "unit-driver", "label": "Driver", "parent": "product", "paths": ["render.sh", "tools/score.py"]},
    {"id": "unit-scene-a", "label": "Scene A", "parent": "product", "paths": ["src/scene_a.c"], "depends_on": ["unit-shared"]},
    {"id": "unit-scene-b", "label": "Scene B", "parent": "product", "paths": ["src/scene_b.c"], "depends_on": ["unit-shared"]}]
FREEZE = ["create_workspace", "capture_product_reference", "seal_contract"]


class FilmJob(reference.ProductJob):
    """A real product job of the sample film, with four units in two layers and a scripted author: its
    manifest declares the film, its freeze renders it. No test of its own (tests/test_product_authoring.py
    takes its steps by hand)."""

    def start(self, script, block=None, **options):
        """``block``: the product block of the manifest (the sample's own where None)."""
        self.calls = self.base / "calls"
        self.calls.mkdir()
        runner = self.base / "author.py"
        runner.write_text(AUTHOR.replace("STATE", repr(str(self.calls))).replace("SCRIPT", repr(script)))
        made = {**reference.manifest(block), "capabilities": FILM_UNITS}
        controller = execution.ExecutionController(
            self.root, made, self.state, runner_argv=[sys.executable, "-B", str(runner), "{worktree}", "{job_dir}"],
            allow_execution=True, max_attempts=options.pop("max_attempts", 8), **options)
        selection = {"schema_version": 3, "manifest_sha256": controller.plan["manifest_sha256"], "retain_percent": 50,
                     "locked": [], "excluded": []}
        with patch.object(controller, "_launch"):
            job = controller.submit(selection, "film")
        self.directory = self.state / "jobs" / job["job_id"]
        self.config = json.loads((self.directory / "config.json").read_text())
        begin_session(self.directory, "test")
        self.assertEqual(self.config["strategy"], {"name": "product"})
        self.assertIs(strategies.load(self.config), product)

    def play(self, until="deliver", limit=80):
        """Take the steps the strategy chooses, each with the job's own tool, up to (not with) the step
        ``until``; returns that step, or what ended the order."""
        self.taken = []
        for _ in range(limit):
            step = product.next_step(read_state(self.config))
            if not isinstance(step, strategies.Step) or step.tool == until:
                return step
            result = invoke(self.config, step.tool, step.params, caller=step.caller)
            self.taken.append((step.tool, step.params, result))
            self.assertNotEqual(result.get("outcome"), "blocked", (step, result))
        self.fail("The order did not end: " + ", ".join(self.tools()[-10:]))

    def tools(self):
        # (Without the merge of copies where the job has none to merge, and without the find of repeated passages
        # where the units repeat nothing: the steps change nothing.)
        return [tool + (":" + params["tier"] if "tier" in params else "") + (":" + params["role"] if tool == "run_agent" else "")
                for tool, params, result in self.taken
                if (tool, result.get("outcome")) not in (("merge_identical_files", "unchanged"), (product.PASSAGES, "none"))]

    def held(self):
        """The files of the candidate the job holds, by path."""
        state = read_state(self.config)
        record = next(item for item in ledger.candidates(state) if item["id"] == ledger.candidate(state))
        archive = self.directory / "candidates" / record["id"]
        return {name: (archive / name).read_text() for name in record["archive"]["files"]}

    def original(self, name):
        return (self.root / name).read_text()

    def seen(self, unit, role, number):
        return json.loads((self.calls / (unit + "-" + role + "-" + str(number) + ".json")).read_text())

    def prompt(self, unit, role, number):
        """The prompt the author of that call was started with."""
        return (self.calls / (unit + "-" + role + "-" + str(number) + ".prompt")).read_text()

    def frozen(self, script, **options):
        """The job after its freeze and its first candidate: the id of that candidate."""
        self.start(script, **options)
        for name in FREEZE:
            self.assertNotIn(invoke(self.config, name).get("outcome"), ("blocked", "failed"), name)
        return invoke(self.config, "start_from_original")["candidate_id"]

    def call(self, name, **params):
        return invoke(self.config, name, params)

    def files(self, candidate_id):
        """The files of the saved candidate ``candidate_id``, by path."""
        state = read_state(self.config)
        record = next(item for item in ledger.candidates(state) if item["id"] == candidate_id)
        return {name: (self.directory / "candidates" / candidate_id / name).read_text() for name in record["archive"]["files"]}
