# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The report of a product job beside its tables (report_site with product_evidence): the worst frames of a render
that was compared at its pictures and the pictures in the site, the lines that never ran, the repeated passages;
and the report a delivery without any of them always had.

The delivery's block is one the report knows today. The records beside it are made in the shapes their makers write
(test_product_evidence), and the job's evidence directory holds small PNG files.
"""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from nanolize import execution, product_contract, product_evidence, product_result
from nanolize import report_publication as publication
from nanolize.capabilities import plan_capabilities
from nanolize.job_tools import deliver
from nanolize.report_publication import _snapshot
from nanolize.report_site import PRODUCT_METHODOLOGY, build_report_data, write_report_site
from test_product_evidence import COVERAGE, FOLDER, OUTPUT, measured, pictures, png, repeated
from test_public_view import embedded_payload

PRIVATE = ("PRIVATE_ARGV", "PRIVATE_ENV_VALUE", "/srv/private", "ab" * 32)
TEXT = ("index.html", "data.json", "evidence.json", "metrics.csv")  # the files of every report site
# The job's product block, as its manifest declares it.
MANIFEST = {"kind": "video", "env": {"RENDER_TOKEN": "PRIVATE_ENV_VALUE"}, "commands": [
    {"id": "film", "tier": "full", "argv": ["./render.sh", "PRIVATE_ARGV"], "outputs": [OUTPUT]}]}
REPORT_JS = Path(__file__).resolve().parents[1] / "src" / "nanolize" / "assets" / "report.js"
# What the report's page makes of a report (the payload's ``report``, on its standard input), run by node with the
# page's own script: the block of a product job, built with a factory of plain objects as the page's tests build it.
PAGE = """
const report=require(process.argv[1]);
const make=(tag,text,className)=>({tag,text:text??null,className:className??null,children:[],dataset:{},append(...nodes){this.children.push(...nodes);}});
const all=(node,found=[])=>{found.push(node);for(const child of node.children||[])all(child,found);return found;};
let raw="";
process.stdin.on("data",chunk=>{raw+=chunk;}).on("end",()=>{
  const block=report.productBlock(make,JSON.parse(raw));
  const table=id=>{const found=all(block).find(node=>node.id===id);
    return found?{columns:found.children[0].children[0].children.map(cell=>cell.text),rows:found.children[1].children.map(row=>row.children.map(cell=>cell.text))}:null;};
  process.stdout.write(JSON.stringify({order:block.children.map(node=>node.id||node.text||node.tag),headline:block.children[0].text,
    visual:table("report-product-visual"),frames:table("report-product-frames-1"),texts:all(block).map(node=>node.text).filter(Boolean),
    pictures:all(block).filter(node=>node.tag==="img").map(node=>node.src)}));
});
"""


@contextlib.contextmanager
def reports_repository(base):
    """Publication into a bare repository of this machine in the place of a public one, as
    tests/test_report_publication.py does it: nothing is created or sent anywhere else. Yields what was asked of
    the provider and of git (a list that grows), and a function that lists the files of the published branch."""
    remote = Path(tempfile.mkdtemp(prefix="reports-", dir=base)) / "reports.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    asked, real = [], publication._run

    def git(*arguments):
        return subprocess.run(["git", "--git-dir", str(remote), *arguments], capture_output=True, text=True).stdout

    def run(argv, **options):
        asked.append(list(argv))
        if "remote" in argv and "add" in argv:
            argv = [*argv[:-1], str(remote)]
        return real(argv, **options)

    def api(endpoint, *, method="GET", data=None, missing=False):
        asked.append([endpoint, method])
        if endpoint.endswith("/pages/builds/latest"):
            return {"status": "building", "commit": git("rev-parse", "gh-pages").strip()}
        if endpoint.endswith("/pages"):
            return {"source": {"branch": "gh-pages", "path": "/"}, "public": True, "html_url": "https://reports.example/film/"}
        return {"private": False}

    with mock.patch.object(publication, "_run", side_effect=run), mock.patch.object(publication, "_api", side_effect=api), \
            mock.patch.object(publication, "_verify_url", return_value=False):
        yield asked, lambda: git("ls-tree", "-r", "--name-only", "gh-pages").splitlines()


class ProductReportEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="nanolize-product-report-evidence-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.base = Path(cls.temporary.name).resolve()
        cls.root = cls.base / "worktree"
        cls.root.mkdir()
        (cls.root / "scene.py").write_text("def frame(n):\n    return n * 2\n")
        (cls.root / "render.sh").write_text("#!/bin/sh\npython3 scene.py\n")
        cls.git("init", "-q")
        cls.git("add", "-A")
        cls.git("commit", "-qm", "the delivered code")
        cls.head = cls.git("rev-parse", "HEAD")
        cls.plan = plan_capabilities(cls.root, {
            "schema_version": 1, "name": "Film", "goal": "Render the film",
            "capabilities": [{"id": "product", "label": "The product", "required": True},
                             {"id": "unit-scene-a", "label": "Scene a", "parent": "product", "paths": ["scene.py"]}],
            "checks": [],
            "product": {"kind": "video", "env": {"RENDER_TOKEN": "PRIVATE_ENV_VALUE"}, "commands": [
                {"id": "film", "tier": "full", "argv": ["./render.sh", "PRIVATE_ARGV"], "outputs": [OUTPUT]}]}}, 100, scope_preset="all")

    @classmethod
    def git(cls, *arguments):
        return subprocess.run(["git", "-C", str(cls.root), "-c", "user.name=nanolize", "-c", "user.email=nanolize@example.com",
                               *arguments], check=True, capture_output=True, text=True).stdout.strip()

    def setUp(self):
        # A job of its own for each test, of the one delivered tree: its records lie beside the tree, its evidence
        # pictures in its product directory.
        self.job = Path(tempfile.mkdtemp(prefix="job-", dir=self.base))
        (self.job / "worktree").symlink_to(self.root, target_is_directory=True)
        self.directory = self.job / "product" / product_evidence.DIRECTORY

    @staticmethod
    def block(**changes):
        """The ``product`` block of a delivery's result whose one command differs from the original's."""
        return {"kind": "video", "match": "exact",
                "commands": [{"id": "film", "tier": "full", "status": "different", "bytes_equal": False, "frames": 192,
                              "audio_units": 0, "seconds": 41.2, "picture": "1920x1080", "outputs": 1}],
                "hidden_values": None, "original_jitter": None, "candidate_difference": None, "tolerance": None,
                "units": [{"id": "unit-scene-a", "original_tokens": 1200, "tokens": 800, "state": "reduced", "reverted_files": 0}],
                "size": {"original_tokens": 20000, "need_tokens": 1200, "delivered_tokens": 800, "new_files": 0, "new_tokens": 0},
                "not_held": ["Only the declared commands are held: nothing else the project does was compared."],
                "left_out": None, **changes}

    def gathered(self, *frames, tier="full", **changes):
        """What a delivery hands over of the one command, with the pictures of ``frames`` in the job's directory."""
        entries = [pictures(self.directory, frame, values=(frame, 100 + frame, 8)) for frame in frames]
        return {"directory": str(self.directory), "commands": {"film": {"tier": tier, "outputs": {OUTPUT: {
            "verdict": measured(within=False, evidence=entries, **changes), "picture": "1920x1080", "pictures": 192}}}}}

    def record(self, **changes):
        """What a product delivery hands over in the place of a verification, with the block in it."""
        return {"plan": self.plan, "status": "delivered_with_failures", "candidate_git_head": self.head,
                "product": self.block(), **changes}

    def test_a_report_names_the_worst_frames_and_says_that_frames_of_the_film_are_in_it(self):
        plain = build_report_data(self.root, self.record())
        handed = self.gathered(17, 18)
        record = self.record(product_evidence=handed)
        before = copy.deepcopy(record)
        report = build_report_data(self.root, record)
        self.assertEqual(record, before)
        self.assertEqual(report["product"]["evidence"], product_evidence.shown(handed))
        (output,) = report["product"]["evidence"]["commands"][0]["outputs"]
        self.assertEqual(([frame["frame"] for frame in output["frames"]], output["figures"]["largest_block"]["frames"]), ([17, 18], [17, 18, 3]))
        self.assertEqual(output["frames"][0]["candidate"], "evidence/film/%s/frame-17-candidate.png" % FOLDER)
        # Everything else of the report is what the delivery without the record has; its id is of what it says.
        self.assertEqual({key: value for key, value in report["product"].items() if key != "evidence"}, plain["product"])
        self.assertEqual([report[key] for key in ("binding", "summary", "nodes")], [plain[key] for key in ("binding", "summary", "nodes")])
        self.assertNotEqual(report["report_id"], plain["report_id"])
        self.assertNotEqual(build_report_data(self.root, self.record(product_evidence=self.gathered(17)))["report_id"], report["report_id"])
        # It says how the frames are read, what the pictures are and, in place of the sentence that no media is
        # included, that frames of the film are.
        self.assertEqual(report["methodology"], [*PRODUCT_METHODOLOGY[:-1], product_evidence.FRAMES_SAID, product_evidence.SHOWN_SAID,
                                                 product_evidence.PICTURES_SAID])
        self.assertNotIn(PRODUCT_METHODOLOGY[-1], report["methodology"])
        # Where the job's pictures are, and whatever else the record holds, is no part of a report.
        loud = copy.deepcopy(handed)
        loud["commands"]["film"]["outputs"][OUTPUT]["verdict"].update(argv=["PRIVATE_ARGV"], packs=["/srv/private/x.nut"],
                                                                      unreadable="/srv/private/x.nut: no such file")
        self.assertEqual(build_report_data(self.root, self.record(product_evidence=loud)), report)
        # Why a comparison could not write its pictures is a text of the job's own: the report says that it could
        # not, by a plain yes, and never why.
        loud["commands"]["film"]["outputs"][OUTPUT]["verdict"].update(evidence_error="/srv/private/evidence: No space left on device")
        failed = build_report_data(self.root, self.record(product_evidence=loud))
        self.assertIs(failed["product"]["evidence"]["commands"][0]["outputs"][0]["unwritten"], True)
        for secret in (*PRIVATE, str(self.base)):
            self.assertNotIn(secret, json.dumps(failed))
        for secret in (*PRIVATE, str(self.base)):
            self.assertNotIn(secret, json.dumps(report))
        # The block may be given as the argument as well: the record beside it is read all the same.
        record = self.record(product_evidence=handed)
        block = record.pop("product")
        self.assertEqual(build_report_data(self.root, record, product=block), report)

    def delivered(self, *statuses, repository=None, folders=None):
        """A job sealed in visual mode whose one command was compared once for each of ``statuses`` (the newest
        last; a render outside the bounds has the pictures of frame 9, one within them those of frames 17 and 18),
        delivered by the functions a delivery makes its block, its record for the report and its site with:
        (the site, the block). ``repository``: the public repository the job publishes its report to; what the
        delivery answers of its report is ``self.made``, the words of its events ``self.events``. ``folders``:
        {status: the folder of that comparison's own pictures, as its verdict names it}; a comparison that is not
        in it names none, and its pictures lie in the output's folder itself."""
        folders = folders or {}
        accepted = product_contract.seal_acceptance("visual", "visual", bounds=1, at="pictures")
        sealed = {"match": "visual", "acceptance": accepted, "commands": {"film": {"tier": "full", "reference": {
            "frames": 192, "audio_units": 0, "picture": "1920x1080",
            "visual": {OUTPUT: {"pictures": 192, "picture": "1920x1080", "pix_fmt": "rgb48be", "sha256": ["ab" * 32]}}}}}}
        (self.job / "product").mkdir(exist_ok=True)
        (self.job / "product" / "contract.json").write_text(json.dumps(sealed))
        verdicts = {"different": measured(within=False, share=1.4, evidence=[
                        pictures(self.directory, 9, values=(9, 109, 8), at=folders.get("different"))]),
                    "within_bounds": measured(evidence=[
                        pictures(self.directory, frame, values=(frame, 100 + frame, 8), at=folders.get("within_bounds")) for frame in (17, 18)])}
        for status, name in folders.items():
            verdicts[status][product_evidence.AT] = name
        observations = [{"kind": "product", "match": "visual", "commands": [
            {"id": "film", "tier": "full", "status": status, "bytes_equal": False, "seconds": 41.2,
             "difference": {"visual": {OUTPUT: verdicts[status]}}}]} for status in statuses]
        config = {"job_dir": str(self.job), "product": MANIFEST, **({"report_repository": repository} if repository else {})}
        bound = {"product": observations, "product_match": "visual", "product_hidden": ()}
        block = product_result.build(MANIFEST, observations=observations, contract=sealed)
        status = "succeeded" if statuses[-1] == "within_bounds" else "delivered_with_failures"
        frames = deliver._product_frames(config, bound)
        # (The record the delivery hands the step that makes and publishes its report: for a second delivery of it.)
        self.handed = {"plan": self.plan, "status": status, "candidate_git_head": self.head, "product": block,
                       product_evidence.KEY: frames}
        self.events = []
        with mock.patch.object(execution, "_event", side_effect=lambda directory, phase, message, *more, **fields: self.events.append(message)), \
                mock.patch.object(execution, "_guard"):
            self.made = deliver._product_report_site(config, self.plan, self.head, status, {"product": block}, frames)
        self.assertEqual(self.made["status"], "generated", self.made)
        return Path(json.loads((self.job / "report-site.json").read_text())["site_dir"]), block

    def test_a_delivery_in_visual_mode_walks_from_its_rows_to_a_site_with_the_frames_of_the_pass_within_the_bounds(self):
        """From the rows of a job's journal to its report's site, by the delivery's own functions: the block
        (product_result.build), the record for the report (deliver._product_frames), the site
        (deliver._product_report_site). The command rendered outside the bounds first and within them then."""
        site, block = self.delivered("different", "within_bounds")
        self.assertEqual((block["match"], block["acceptance"]["mode"], [row["status"] for row in block["commands"]]),
                         ("visual", "visual", ["within_bounds"]))
        data = json.loads((site / "data.json").read_text())
        product = data["product"]
        self.assertEqual((data["summary"]["status"], product["match"], [row["status"] for row in product["commands"]]),
                         ("succeeded", "visual", ["within_bounds"]))
        # What the pass used of the bounds is the block's, and the frames are those of the same render, the newest:
        # each figure has the same words, reading, bound and share in both.
        (command,) = product["evidence"]["commands"]
        (output,) = command["outputs"]
        self.assertEqual((command["id"], output["output"], output["within"], output["picture"], output["pictures"]),
                         ("film", OUTPUT, True, "1920x1080", 192))
        self.assertEqual((product["visual"]["bounds"], product["visual"]["commands"], product["visual"]["worst"], product["visual"]["share"]),
                         (1, 1, output["worst"], output["share"]))
        self.assertEqual(list(output["figures"]), list(product_evidence.FIGURES))
        numbers = ("what", "reading", "bound", "share")  # (the mode's record also says each figure's command and whether its bound is the wider one)
        self.assertEqual({name: {key: said[key] for key in numbers} for name, said in output["figures"].items()},
                         {name: {key: said[key] for key in numbers} for name, said in product["visual"]["figures"].items()})
        self.assertEqual(([frame["frame"] for frame in output["frames"]], output["left_out"]),
                         ([17, 18], {"changed": 0, "unreadable": 0, "too_large": 0}))
        # The site holds the pictures of those frames and no other (not the earlier render's frame 9), its manifest
        # lists them, and it says that frames of the film are in it.
        held = ["evidence/film/%s/frame-%d-%s.png" % (FOLDER, frame, side) for frame in (17, 18) for side in product_evidence.SIDES]
        self.assertEqual(sorted(path.relative_to(site).as_posix() for path in site.rglob("*") if path.is_file()),
                         sorted([*TEXT, "nanolize-report-site.json", *held]))
        self.assertEqual(sorted(row["path"] for row in json.loads((site / "nanolize-report-site.json").read_text())["files"]), sorted([*TEXT, *held]))
        self.assertEqual([(site / name).read_bytes() for name in held[:3]], [png(17), png(117), png(8)])
        self.assertEqual(data["methodology"], [*PRODUCT_METHODOLOGY[:-1], product_evidence.FRAMES_SAID, product_evidence.SHOWN_SAID,
                                               product_evidence.PICTURES_SAID])
        # The page reads the same report, and nothing of the job but what the report holds is in the site.
        self.assertEqual(embedded_payload((site / "index.html").read_bytes())["report"], data)
        for name in (*TEXT, *held):
            for secret in (*PRIVATE, str(self.base)):
                self.assertNotIn(secret.encode(), (site / name).read_bytes(), name)
        self.assertEqual(_snapshot(site)[0]["report_id"], data["report_id"])

    def test_a_delivery_whose_render_is_outside_the_bounds_has_its_frames_and_no_figures_of_a_pass(self):
        site, block = self.delivered("within_bounds", "different")
        self.assertEqual(([row["status"] for row in block["commands"]], block["visual"]), (["different"], None))
        product = json.loads((site / "data.json").read_text())["product"]
        self.assertIsNone(product["visual"])
        (output,) = product["evidence"]["commands"][0]["outputs"]
        self.assertEqual((output["within"], output["share"], [frame["frame"] for frame in output["frames"]]), (False, 1.4, [9]))
        self.assertEqual(sorted(path.name for path in (site / "evidence" / "film" / FOLDER).iterdir()),
                         sorted("frame-9-%s.png" % side for side in product_evidence.SIDES))

    def test_a_delivery_shows_the_pictures_of_the_comparison_it_was_decided_by_and_not_a_later_ones(self):
        """Each comparison keeps its pictures in a folder of its own, which its verdict names. The change that was
        compared within the bounds is delivered. A change compared after it was put back: its row is none of the
        delivery's, and it left pictures of the same frames under the same names, in its own folder."""
        kept, put_back = "a1b2c3d4e5f60718", "8170f6e5d4c3b2a1"
        for frame in (17, 18):
            pictures(self.directory, frame, values=(200, 201, 202), at=put_back)
        site, _ = self.delivered("within_bounds", folders={"within_bounds": kept, "different": put_back})
        handed = self.handed[product_evidence.KEY]["commands"]["film"]["outputs"][OUTPUT]["verdict"]
        self.assertEqual((handed["evidence_at"], [entry["frame"] for entry in handed["evidence"]]), (kept, [17, 18]))
        (output,) = json.loads((site / "data.json").read_text())["product"]["evidence"]["commands"][0]["outputs"]
        self.assertEqual(([frame["frame"] for frame in output["frames"]], output["left_out"]),
                         ([17, 18], {"changed": 0, "unreadable": 0, "too_large": 0}))
        # The site holds the delivered comparison's pictures, at the paths a site always had.
        held = ["evidence/film/%s/frame-%d-%s.png" % (FOLDER, frame, side) for frame in (17, 18) for side in product_evidence.SIDES]
        self.assertEqual(sorted(path.relative_to(site).as_posix() for path in site.rglob("*") if path.is_file()),
                         sorted([*TEXT, "nanolize-report-site.json", *held]))
        self.assertEqual([(site / name).read_bytes() for name in held[:3]], [png(17), png(117), png(8)])
        # The folders' names are the job's own: no file of the site has one, and none of its copy for publication,
        # which counts the frames the delivered comparison wrote pictures of.
        _, away, _ = self.copies()
        for folder in (site, away):
            for path in (path for path in folder.rglob("*") if path.is_file()):
                for name in (kept, put_back, "evidence_at"):
                    self.assertNotIn(name.encode(), path.read_bytes(), path.name)
        (left,) = json.loads((away / "data.json").read_text())["product"]["evidence"]["commands"][0]["outputs"]
        self.assertEqual((left["frames"], left["not_published"], left["left_out"]), ([], 2, output["left_out"]))

    def test_a_delivery_whose_row_names_its_folder_in_another_way_has_a_report_without_a_picture(self):
        # The name leads to the output's own folder, where the row's pictures lie: it is no bare name of a folder,
        # and the report reads nothing by it.
        site, _ = self.delivered("within_bounds", folders={"within_bounds": "."})
        self.assertTrue((self.directory / "film" / FOLDER / "frame-17-original.png").is_file())
        data = json.loads((site / "data.json").read_text())
        (output,) = data["product"]["evidence"]["commands"][0]["outputs"]
        self.assertEqual((output["frames"], output["left_out"]), ([], {"changed": 0, "unreadable": 2, "too_large": 0}))
        self.assertEqual(output["figures"]["largest_block"]["frames"], [17, 18, 3])
        self.assertEqual(sorted(path.name for path in site.iterdir()), sorted([*TEXT, "nanolize-report-site.json"]))
        self.assertEqual(data["methodology"], [*PRODUCT_METHODOLOGY[:-1], product_evidence.FRAMES_SAID, PRODUCT_METHODOLOGY[-1]])
        (left,) = json.loads((self.copies()[1] / "data.json").read_text())["product"]["evidence"]["commands"][0]["outputs"]
        self.assertEqual((left["frames"], left["not_published"], left["left_out"]), ([], 0, output["left_out"]))

    def copies(self):
        """(the site of the job's report, its copy for publication, the job's record of its report site)."""
        record = json.loads((self.job / "report-site.json").read_text())
        return Path(record["site_dir"]), Path(record["published_site_dir"]), record

    def test_a_delivery_whose_report_holds_pictures_makes_a_copy_for_publication_that_holds_none(self):
        """A report that is published holds no picture of the film. The delivery makes the copy with a repository
        for reports or without one, so that there is always a site that may be published."""
        self.delivered("different", "within_bounds")
        site, away, record = self.copies()
        self.assertEqual((away.parent, away.name[:22], away.is_dir(), site.name[:22] == away.name[:22]),
                         (self.job, "report-site-published-", True, False))
        self.assertEqual(self.made, {"status": "generated", "report_id": record["report_id"], "publication_status": "not_requested"})
        # The copy is a site of its own: the four files of every report site and a manifest that lists those four
        # with their digests. It holds no picture and no folder.
        self.assertEqual(sorted(path.name for path in away.iterdir()), sorted([*TEXT, "nanolize-report-site.json"]))
        manifest, files = _snapshot(away)
        self.assertEqual(([row["path"] for row in manifest["files"]], sorted(files)), (sorted(TEXT), sorted([*TEXT, "nanolize-report-site.json"])))
        local, copied = (json.loads((folder / "data.json").read_text()) for folder in (site, away))
        # It says what the job's own report says, the frames by their numbers, but for the pictures: of the output
        # it says how many frames' pictures it does not hold.
        (shown,), (left,) = (data["product"]["evidence"]["commands"][0]["outputs"] for data in (local, copied))
        self.assertEqual([frame["frame"] for frame in shown["frames"]], [17, 18])
        self.assertEqual({**left, "frames": shown["frames"]}, {**shown, "not_published": 2})
        self.assertEqual((left["frames"], left["figures"]["largest_block"]["frames"]), ([], [17, 18, 3]))
        self.assertEqual({key: value for key, value in copied["product"].items() if key != "evidence"},
                         {key: value for key, value in local["product"].items() if key != "evidence"})
        self.assertEqual([copied[key] for key in ("binding", "summary", "nodes")], [local[key] for key in ("binding", "summary", "nodes")])
        # It keeps the sentence that no media is included, and says where the pictures are.
        self.assertEqual(copied["methodology"], [*PRODUCT_METHODOLOGY[:-1], product_evidence.FRAMES_SAID,
                                                 product_evidence.NOT_PUBLISHED_SAID, PRODUCT_METHODOLOGY[-1]])
        # It says other things than the job's own report, so it has a report id of its own, in all its files.
        self.assertNotEqual(copied["report_id"], local["report_id"])
        self.assertEqual((manifest["report_id"], json.loads((away / "evidence.json").read_text())["report_id"]), (copied["report_id"],) * 2)
        self.assertEqual(embedded_payload((away / "index.html").read_bytes())["report"], copied)
        for name in TEXT:
            for word in (b"frame-17-", b"frame-18-", b"\x89PNG", *(secret.encode() for secret in (*PRIVATE, str(self.base)))):
                self.assertNotIn(word, (away / name).read_bytes(), name)
        # The job's record of its report site is of the site that holds the pictures, and names the copy beside it;
        # the copy has a record of its own.
        self.assertEqual((record["site_dir"], record["index_path"], record["report_id"]), (str(site), str(site / "index.html"), local["report_id"]))
        saved = json.loads((self.job / "report-site-published.json").read_text())
        self.assertEqual((saved["site_dir"], saved["report_id"], saved["manifest_sha256"]),
                         (str(away), copied["report_id"], hashlib.sha256((away / "nanolize-report-site.json").read_bytes()).hexdigest()))
        # No picture is read for it: the same writer makes the same copy where the job's pictures are gone.
        shutil.rmtree(self.directory)
        write_report_site(self.root, product_evidence.published(self.handed), self.job / "again")
        self.assertEqual(json.loads((self.job / "again" / "data.json").read_text()), copied)
        # A second delivery of the same record finds both sites as it recorded them, and makes none again.
        with mock.patch("nanolize.report_site.write_report_site", side_effect=AssertionError("a site was made again")):
            again = execution._deliver_report_site({"job_dir": str(self.job)}, self.handed, {"status": "not_configured"})
        self.assertEqual((again, self.copies()[:2]), (self.made, (site, away)))

    def test_a_report_without_pictures_has_no_copy_and_is_published_as_it_always_was(self):
        record = self.record()
        with reports_repository(self.base) as (asked, tree), mock.patch.object(execution, "_event") as event, mock.patch.object(execution, "_guard"):
            made = execution._deliver_report_site({"job_dir": str(self.job), "report_repository": "example/reports"}, record,
                                                  {"status": "not_configured"})
        self.assertEqual((made["status"], made["publication_status"]), ("generated", "pending"), made)
        saved = json.loads((self.job / "report-site.json").read_text())
        self.assertNotIn("published_site_dir", saved)
        self.assertEqual(sorted(path.name for path in self.job.iterdir() if path.name.startswith("report-site")),
                         sorted([Path(saved["site_dir"]).name, "report-site.json"]))
        # What is published is the site itself, under the words the event always had.
        self.assertEqual(tree(), sorted([".nojekyll", *("reports/%s/%s" % (saved["report_id"], name) for name in (*TEXT, "nanolize-report-site.json"))]))
        self.assertEqual([call.args[2] for call in event.call_args_list], ["Publishing this run's public-safe functional graph report."])
        self.assertTrue(asked)

    def test_a_delivery_publishes_the_copy_without_pictures_and_the_site_that_holds_them_is_refused(self):
        """Every way a report leaves the machine goes through report_publication.publish_report_site: the
        delivery of a job with a repository for reports, the tool, the command line."""
        from nanolize import mcp_server
        from nanolize.cli import main
        with reports_repository(self.base) as (asked, tree):
            self.delivered("within_bounds", repository="example/reports")
            site, away, record = self.copies()
            copied = json.loads((away / "data.json").read_text())
            # The delivery published the copy: the repository holds its five files under its own report id, and no
            # picture; the event says what was left out; the delivery's answer is of the job's own report.
            self.assertEqual(tree(), sorted([".nojekyll", *("reports/%s/%s" % (copied["report_id"], name)
                                                             for name in (*TEXT, "nanolize-report-site.json"))]))
            self.assertEqual(self.events, ["Publishing this run's public-safe functional graph report without the pictures of "
                                           "frames of the film, which stay in the local report."])
            self.assertEqual((self.made["report_id"], self.made["publication_status"]), (record["report_id"], "pending"))
            self.assertEqual(self.made["publication"]["expected_url"], "https://reports.example/film/reports/%s/" % copied["report_id"])
            self.assertEqual(json.loads((self.job / "report-publication.json").read_text())["report_id"], copied["report_id"])
            sent = len(asked)
            # The site that holds the pictures is refused before anything is asked of the provider or of git, by
            # the function itself, through the tool and from the command line.
            self.assertTrue(any(name.startswith("evidence/") for name in _snapshot(site)[1]))
            with self.assertRaisesRegex(ValueError, "a report that is published holds no picture of the film.*published_site_dir"):
                publication.publish_report_site(site, "example/reports", allow_publication=True)
            with self.assertRaisesRegex(Exception, "ValueError: This report site holds pictures of frames of a film"):
                mcp_server.publish_report_site(str(site), "example/reports", allow_publication=True)
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                code = main(["report-publish", str(site), "--repository", "example/reports", "--allow-publication", "--json"])
            self.assertEqual((code, json.loads(stream.getvalue())["error"]), (2, "ValueError"))
            self.assertIn("holds no picture of the film", json.loads(stream.getvalue())["message"])
            self.assertEqual(len(asked), sent)
            # The copy is taken by each of them; publishing it again adds nothing.
            head = tree()
            self.assertEqual(publication.publish_report_site(away, "example/reports", allow_publication=True)["status"], "pending")
            self.assertEqual(mcp_server.publish_report_site(str(away), "example/reports", allow_publication=True)["status"], "pending")
            self.assertEqual(tree(), head)
        self.assertEqual(publication.PICTURES, product_evidence.SITE + "/")

    def test_a_copy_for_publication_that_is_not_the_one_the_job_recorded_is_not_published(self):
        with reports_repository(self.base) as (asked, tree):
            self.delivered("within_bounds")
            site, away, _ = self.copies()
            saved, listed = self.job / "report-site-published.json", away / "nanolize-report-site.json"
            record, manifest = json.loads(saved.read_text()), listed.read_text()

            def again():
                with mock.patch.object(execution, "_event"), mock.patch.object(execution, "_guard"):
                    return execution._deliver_report_site({"job_dir": str(self.job), "report_repository": "example/reports"},
                                                          self.handed, {"status": "not_configured"})

            # Somebody puts a picture into the copy and lists it: consistent in itself, and not the copy the
            # delivery recorded.
            (away / "evidence").mkdir()
            (away / "evidence" / "frame.png").write_bytes(png(17))
            changed = json.loads(manifest)
            changed["files"].append({"path": "evidence/frame.png", "sha256": hashlib.sha256(png(17)).hexdigest()})
            listed.write_text(json.dumps(changed))
            _snapshot(away)
            made = again()
            self.assertEqual((made["status"], made["publication_status"]), ("failed", "not_attempted"))
            self.assertIn("no longer matches", json.loads((self.job / "report-site-error.json").read_text())["error"])
            # The copy as it was, with a record that is gone, that names another folder, that is of another record.
            shutil.rmtree(away / "evidence")
            listed.write_text(manifest)
            for change in (None, {"site_dir": str(site)}, {"evidence_sha256": "0" * 64}):
                saved.unlink(missing_ok=True)
                if change:
                    saved.write_text(json.dumps({**record, **change}))
                self.assertEqual(again()["status"], "failed", change)
            self.assertEqual((asked, tree()), ([], []))
            # As the delivery recorded it, it is published.
            saved.write_text(json.dumps(record))
            self.assertEqual(again()["publication_status"], "pending")
            self.assertEqual(len(tree()), 6)

    def test_the_other_maker_of_a_report_site_takes_no_record_of_a_product_delivery(self):
        """create_run_report (the tool, and `nanolize report` with --site) makes a site of a saved capability
        verification. The record a product delivery hands its report is none, with the pictures or without."""
        from nanolize.workflow import create_run_report
        saved = self.job / "handed.json"
        for record in (self.record(product_evidence=self.gathered(17)), self.record(),
                       {**self.record(product_evidence=self.gathered(17)), "operation": "capability_verification"}):
            saved.write_text(json.dumps(record))
            with self.assertRaises(ValueError):
                create_run_report(self.root, saved, site_output=str(self.job / "site"), auto_repair=False)
            self.assertFalse((self.job / "site").exists())

    @unittest.skipIf(shutil.which("node") is None, "The report page's script cannot be run here: node is not installed")
    def test_the_page_of_a_delivery_in_visual_mode_states_the_readings_once_and_shows_the_pictures_of_its_site(self):
        """The walk's last step: what the page makes of the report the site holds (PAGE)."""
        def page(site):
            report = embedded_payload((site / "index.html").read_bytes())["report"]
            done = subprocess.run(["node", "-e", PAGE, str(REPORT_JS)], input=json.dumps(report), capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            return json.loads(done.stdout), report["product"]

        site, _ = self.delivered("different", "within_bounds")
        shown, product = page(site)
        self.assertTrue(shown["headline"].startswith("Visual mode, succeeded: 1 of 1 command rendered identical to the original's or within the "
                                                     "bounds of version 1 (0 identical, 1 within the bounds)"), shown["headline"])
        # The table of the mode states each figure once; the frames stand right after it, under the same words,
        # and state no reading, bound or share a second time.
        words = [said["what"][0].upper() + said["what"][1:] for said in product["visual"]["figures"].values()]
        self.assertEqual((shown["visual"]["columns"], [row[0] for row in shown["visual"]["rows"]]),
                         (["Figure", "Command", "Reading", "Bound", "Share of the bound used"], words))
        self.assertEqual(shown["visual"]["rows"][0][1:], ["film", "1.22", "2", "61%"])
        self.assertEqual(shown["order"].index("report-product-evidence"), shown["order"].index("report-product-visual") + 1)
        self.assertEqual((shown["frames"]["columns"], [row[0] for row in shown["frames"]["rows"]]),
                         (["Figure", "Worst frames", "Frames outside the bound"], words))
        self.assertEqual(shown["frames"]["rows"][0][1:], ["17, 18, 3", "none"])
        for number in ("1.22", "61%", "0.25"):
            self.assertEqual(shown["texts"].count(number), 1, number)
        # Every picture the page shows is a file of the site: of each frame the original's and the delivered
        # code's twice (side by side, and in one place to switch between) and their difference once.
        held = ["evidence/film/%s/frame-%d-%s.png" % (FOLDER, frame, side) for frame in (17, 18) for side in product_evidence.SIDES]
        self.assertEqual((sorted(set(shown["pictures"])), len(shown["pictures"])), (sorted(held), 10))
        for name in shown["pictures"]:
            self.assertTrue((site / name).is_file(), name)
        # The page of the copy for publication needs no file the copy does not hold: it shows no picture, says in
        # their place where they are, and says of the frames what the job's own page says.
        copied, _ = page(self.copies()[1])
        self.assertEqual(copied["pictures"], [])
        self.assertEqual([copied[key] for key in ("headline", "visual", "frames", "order")], [shown[key] for key in ("headline", "visual", "frames", "order")])
        said = ("The pictures the comparison wrote of 2 frames are not in this copy of the report, which is the one made for "
                "publication: a report that is published holds no picture of the film. The report the job keeps on the machine it "
                "ran on shows them, or says why it does not show one.")
        self.assertEqual((copied["texts"].count(said), shown["texts"].count(said)), (1, 0))
        self.assertNotIn("No picture of a frame is on record for this file.", copied["texts"])
        self.assertEqual([text for text in copied["texts"] if "side by side" in text or "Switch between" in text], [])
        # A render outside the bounds: no table of the mode, and the output states its own readings with its frames.
        self.job = Path(tempfile.mkdtemp(prefix="job-", dir=self.base))
        (self.job / "worktree").symlink_to(self.root, target_is_directory=True)
        self.directory = self.job / "product" / product_evidence.DIRECTORY
        shown, product = page(self.delivered("different")[0])
        self.assertEqual((shown["visual"], shown["frames"]["columns"]),
                         (None, ["Figure", "Largest reading", "Bound", "Share of the bound", "Worst frames", "Frames outside the bound"]))
        self.assertIn("No render passed within the bounds: no bound was used.", shown["texts"])
        self.assertEqual(sorted(set(shown["pictures"])), sorted("evidence/film/%s/frame-9-%s.png" % (FOLDER, side) for side in product_evidence.SIDES))

    def test_a_pass_within_the_bounds_has_its_frames_beside_what_it_used_of_the_bounds(self):
        """A job compared in visual mode whose command passed within the bounds. The report holds what the pass used
        of the bounds (of the block: ``visual``) and beside it the frames of the same render with their pictures (of
        the record the delivery hands over: ``evidence``). Both are read from the same rows: each figure has the
        same words, reading, bound and share in both, which is how the page knows not to state them twice."""
        verdict = measured(evidence=[pictures(self.directory, 17, values=(17, 117, 8))])
        rows = {"film": {"id": "film", "tier": "full", "status": "within_bounds", "difference": {"visual": {OUTPUT: verdict}}}}
        accepted = product_contract.seal_acceptance("visual", "visual", bounds=1, at="pictures")
        block = self.block(match="visual", acceptance=accepted, visual=product_result.visual("visual", rows, accepted),
                           commands=[{**self.block()["commands"][0], "status": "within_bounds"}])
        sealed = {"match": "visual", "commands": {"film": {"reference": {"visual": {OUTPUT: {"pictures": 192, "picture": "1920x1080"}}}}}}
        handed = product_evidence.gathered(rows, sealed, self.directory, product_result.declared(block))
        site = self.base / "visual-site"
        write_report_site(self.root, self.record(status="succeeded", product=block, product_evidence=handed), site)
        data = json.loads((site / "data.json").read_text())
        product = data["product"]
        self.assertEqual((product["match"], [row["status"] for row in product["commands"]], product["acceptance"]["mode"]),
                         ("visual", ["within_bounds"], "visual"))
        (command,) = product["evidence"]["commands"]
        (output,) = command["outputs"]
        self.assertEqual((command["id"], output["output"], output["within"], output["worst"], output["share"]),
                         ("film", OUTPUT, True, product["visual"]["worst"], product["visual"]["share"]))
        self.assertEqual(list(output["figures"]), list(product["visual"]["figures"]))
        numbers = ("what", "reading", "bound", "share")  # (the mode's record also says each figure's command and whether its bound is the wider one)
        self.assertEqual({name: {key: said[key] for key in numbers} for name, said in output["figures"].items()},
                         {name: {key: said[key] for key in numbers} for name, said in product["visual"]["figures"].items()})
        # The site holds the pictures of the frame, and says that frames of the film are in it.
        self.assertEqual([frame["frame"] for frame in output["frames"]], [17])
        self.assertEqual([(site / output["frames"][0][side]).read_bytes() for side in product_evidence.SIDES], [png(17), png(117), png(8)])
        self.assertEqual(data["methodology"], [*PRODUCT_METHODOLOGY[:-1], product_evidence.FRAMES_SAID, product_evidence.SHOWN_SAID,
                                               product_evidence.PICTURES_SAID])
        self.assertTrue(any("Visual mode" in sentence for sentence in data["methodology"]))
        # A render outside the bounds has its frames too, and the report holds no figures of a pass.
        outside = measured(within=False, share=1.4, evidence=[pictures(self.directory, 9, values=(9, 109, 8))])
        rows = {"film": {**rows["film"], "status": "different", "difference": {"visual": {OUTPUT: outside}}}}
        block = self.block(match="visual", acceptance=accepted, visual=product_result.visual("visual", rows, accepted))
        handed = product_evidence.gathered(rows, sealed, self.directory, product_result.declared(block))
        report = build_report_data(self.root, self.record(product=block, product_evidence=handed))
        self.assertIsNone(report["product"]["visual"])
        (output,) = report["product"]["evidence"]["commands"][0]["outputs"]
        self.assertEqual((output["within"], [frame["frame"] for frame in output["frames"]]), (False, [9]))

    def test_a_delivery_without_the_records_has_the_report_it_always_had(self):
        plain = build_report_data(self.root, self.record())
        self.assertEqual(plain["methodology"], PRODUCT_METHODOLOGY)
        for key in ("evidence", "coverage", "passages"):
            self.assertNotIn(key, plain["product"])
        # No record, an empty one, one that shows nothing (a hidden command's), a block that says the job measured
        # no lines and took no step for passages: the same report, to its id.
        for name, record in (("none", self.record(product_evidence=None)), ("empty", self.record(product_evidence={})),
                             ("no record at all", self.record(product_evidence="within bounds")),
                             ("hidden", self.record(product_evidence=self.gathered(17, tier="hidden"))),
                             ("not measured", self.record(product=self.block(coverage=None, passages=None)))):
            self.assertEqual(build_report_data(self.root, record), plain, name)
        # Its site holds the four files of every report site and lists them as it always did.
        site = self.base / "plain-site"
        write_report_site(self.root, self.record(product_evidence=self.gathered(17, tier="hidden")), site)
        manifest = json.loads((site / "nanolize-report-site.json").read_text())
        self.assertEqual([row["path"] for row in manifest["files"]], sorted(TEXT))
        self.assertEqual(sorted(path.name for path in site.iterdir()), sorted([*TEXT, "nanolize-report-site.json"]))

    def test_the_lines_that_never_ran_and_the_repeated_passages_of_the_block_reach_the_report(self):
        plain = build_report_data(self.root, self.record())
        block = self.block(coverage=copy.deepcopy(COVERAGE), passages=repeated(base="/srv/private/job", argv=["PRIVATE_ARGV"]))
        block["coverage"]["files"] = {"/srv/private/scene.py": [1, 2]}
        report = build_report_data(self.root, self.record(product=block))
        self.assertEqual((report["product"]["coverage"], report["product"]["passages"]),
                         (product_evidence.coverage(COVERAGE), product_evidence.passages(repeated())))
        self.assertEqual({key: value for key, value in report["product"].items() if key not in ("coverage", "passages")}, plain["product"])
        # Each has its paragraph; the report holds no picture, and says as before that no media is included.
        self.assertEqual(report["methodology"], [*PRODUCT_METHODOLOGY[:-1], product_evidence.COVERAGE_SAID, product_evidence.PASSAGES_SAID,
                                                 PRODUCT_METHODOLOGY[-1]])
        only = build_report_data(self.root, self.record(product=self.block(coverage=copy.deepcopy(COVERAGE))))
        self.assertEqual((sorted(set(only["product"]) - set(plain["product"])), only["methodology"]),
                         (["coverage"], [*PRODUCT_METHODOLOGY[:-1], product_evidence.COVERAGE_SAID, PRODUCT_METHODOLOGY[-1]]))
        for secret in PRIVATE:
            self.assertNotIn(secret, json.dumps(report))
        # The page and the site's records hold them as the report does.
        site = self.base / "lines-site"
        write_report_site(self.root, self.record(product=block), site)
        self.assertEqual(json.loads((site / "data.json").read_text()), report)
        self.assertEqual(embedded_payload((site / "index.html").read_bytes())["report"], report)
        self.assertEqual(json.loads((site / "evidence.json").read_text())["product"]["coverage"], report["product"]["coverage"])

    def test_the_site_holds_the_pictures_the_report_names_and_is_no_site_that_is_published(self):
        handed = self.gathered(17, 18, 3)
        handed["commands"]["film"]["outputs"][OUTPUT]["verdict"]["evidence"].append(pictures(self.directory, 40))  # a fourth frame: not shown
        # (A picture the comparison wrote with a text beside it: the site's copy holds the picture alone.)
        loud = png(117, extra=[(b"tEXt", b"Comment\0/srv/private/render PRIVATE_ARGV")])
        (self.directory / "film" / FOLDER / "frame-17-candidate.png").write_bytes(loud)
        handed["commands"]["film"]["outputs"][OUTPUT]["verdict"]["evidence"][0]["sha256"][1] = hashlib.sha256(loud).hexdigest()
        record = self.record(product_evidence=handed)
        report = build_report_data(self.root, record)
        site = self.base / "site"
        receipt = write_report_site(self.root, record, site)
        self.assertEqual((receipt["status"], receipt["report_id"], receipt["public_safe"]), ("generated", report["report_id"], False))
        held = ["evidence/film/%s/frame-%d-%s.png" % (FOLDER, frame, side) for frame in (17, 18, 3) for side in product_evidence.SIDES]
        self.assertEqual(sorted(path.relative_to(site).as_posix() for path in site.rglob("*") if path.is_file()),
                         sorted([*TEXT, "nanolize-report-site.json", *held]))
        # The manifest lists every file of the site but itself, each by its path below the site and with its digest.
        manifest = json.loads((site / "nanolize-report-site.json").read_text())
        self.assertEqual(sorted(row["path"] for row in manifest["files"]), sorted([*TEXT, *held]))
        for row in manifest["files"]:
            self.assertEqual(row["sha256"], hashlib.sha256((site / row["path"]).read_bytes()).hexdigest(), row["path"])
        # The pictures are the ones the job holds, without what a file carries beside its picture.
        self.assertEqual((site / held[0]).read_bytes(), png(17))
        self.assertEqual((site / held[1]).read_bytes(), png(117))
        self.assertEqual((site / held[5]).read_bytes(), png(8))
        for name in (*TEXT, *held):
            for secret in (*PRIVATE, str(self.base)):
                self.assertNotIn(secret.encode(), (site / name).read_bytes(), name)
        # The job's own pictures stay where they are, as they were.
        self.assertEqual((self.directory / "film" / FOLDER / "frame-17-candidate.png").read_bytes(), loud)
        # The page, data.json and evidence.json say the same of the frames; every picture they name is in the site.
        data = json.loads((site / "data.json").read_text())
        self.assertEqual(data, report)
        self.assertEqual(embedded_payload((site / "index.html").read_bytes())["report"], report)
        self.assertEqual(json.loads((site / "evidence.json").read_text())["product"], report["product"])
        named = [frame[side] for frame in data["product"]["evidence"]["commands"][0]["outputs"][0]["frames"] for side in product_evidence.SIDES]
        self.assertEqual(named, held)
        # It is read whole as every report site is: the reader a delivery reads its own site with takes the
        # pictures with it.
        snapshot, files = _snapshot(site)
        self.assertEqual(snapshot["report_id"], report["report_id"])
        self.assertEqual(sorted(files), sorted([*TEXT, "nanolize-report-site.json", *held]))
        self.assertEqual(files[held[1]], png(117))
        # And it is no site that is published: it is refused before the provider is asked or a command is run.
        with mock.patch.object(publication, "_api", side_effect=AssertionError("the provider was asked")), \
                mock.patch.object(publication, "_run", side_effect=AssertionError("a command was run")):
            with self.assertRaisesRegex(ValueError, "a report that is published holds no picture of the film"):
                publication.publish_report_site(site, "example/reports", allow_publication=True)

    def test_a_picture_that_changed_while_the_site_was_written_leaves_no_site(self):
        record = self.record(product_evidence=self.gathered(17))
        place = product_evidence.place

        def late(said, *arguments):
            # A later comparison writes its own pictures of the frame between the report and its site. (Where the
            # report names no picture there is nothing between the two: the copy for publication is such a report.)
            if any(output["frames"] for command in said["commands"] for output in command["outputs"]):
                pictures(self.directory, 17, values=(90, 91, 8))
            return place(said, *arguments)

        site = self.base / "late-site"
        with mock.patch.object(product_evidence, "place", late):
            with self.assertRaisesRegex(ValueError, "changed while the report was made"):
                write_report_site(self.root, record, site)
        self.assertFalse(site.exists())
        # Through the step every delivery makes its site with, that is a failed report and no failed delivery.
        pictures(self.directory, 17, values=(17, 117, 8))  # (the row's own pictures again)
        config = {"job_dir": str(self.job)}
        with mock.patch.object(product_evidence, "place", late):
            failed = execution._deliver_report_site(config, record, {"status": "not_configured"})
        self.assertEqual((failed["status"], failed["publication_status"]), ("failed", "not_attempted"))
        # No site of the report is left, and no record of one. (Its copy for publication, which is made first and
        # holds no picture, is.)
        self.assertEqual([path.name[:22] for path in self.job.iterdir() if path.name.startswith("report-site-") and path.is_dir()],
                         ["report-site-published-"])
        self.assertFalse((self.job / "report-site.json").exists())
        # Made again, the report is of the pictures the job holds now: the frame's are another comparison's, and are left out.
        again = execution._deliver_report_site(config, record, {"status": "not_configured"})
        self.assertEqual(again["status"], "generated", again)
        made = Path(json.loads((self.job / "report-site.json").read_text())["site_dir"])
        output = json.loads((made / "data.json").read_text())["product"]["evidence"]["commands"][0]["outputs"][0]
        self.assertEqual((output["frames"], output["left_out"]), ([], {"changed": 1, "unreadable": 0, "too_large": 0}))
        self.assertFalse((made / "evidence").exists())


if __name__ == "__main__":
    unittest.main()
