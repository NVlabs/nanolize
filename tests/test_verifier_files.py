# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The test-runner, build and lock files of an ecosystem a tree declares are the verifier's: every
candidate holds the original's, an author's own is left out, and they count on neither side of the
size comparison. A tree that does not declare the ecosystem is read as it always was."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from nanolize import code_size, repository, rewrite, verification
from nanolize.capabilities import source_inventory

IDENT = ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "-c", "commit.gpgsign=false"]
PACKAGE = json.dumps({"name": "tool", "type": "module", "scripts": {"test": "vitest run"},
                      "devDependencies": {"vitest": "^3.0.0"}}, indent=2) + "\n"
NODE = {"package.json": PACKAGE, "package-lock.json": json.dumps({"name": "tool", "lockfileVersion": 3, "packages": {}}),
        "tsconfig.json": '{"compilerOptions": {"strict": true}}\n', "tsconfig.build.json": '{"extends": "./tsconfig.json"}\n',
        "vitest.config.ts": "export default { test: { include: ['src/**/*.test.ts'] } };\n",
        "src/index.ts": "export const answer = (): number => 42;\n",
        "src/index.test.ts": "import { answer } from './index';\n", "README.md": "# tool\n"}
PYTHON = {"pyproject.toml": '[project]\nname = "tool"\n', "pytest.ini": "[pytest]\naddopts = -q\n",
          "pkg/core.py": "def f():\n    return 1\n", "tests/test_core.py": "def test_f():\n    assert True\n",
          # Files with a Node name in a project that declares no Node package: nothing of Node's holds for them.
          "tsconfig.json": '{"compilerOptions": {}}\n', "vitest.config.ts": "export default {};\n"}
OWNED = ["package-lock.json", "package.json", "tsconfig.build.json", "tsconfig.json", "vitest.config.ts"]


class Trees(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()

    def tree(self, name, files):
        root = self.base / name
        self.write(root, files)
        for arguments in (["init", "-q", "-b", "main"], ["add", "--all"], ["commit", "-qm", "Base"]):
            subprocess.run(["git", *IDENT, *arguments], cwd=root, check=True, capture_output=True)
        return root

    def write(self, root, files):
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        return root


class NamesTests(unittest.TestCase):
    def test_a_file_is_the_verifiers_by_its_name_in_a_tree_that_declares_its_ecosystem(self):
        node = verification.declared_ecosystems(NODE)
        self.assertEqual(node, frozenset({"node"}))
        self.assertEqual(verification.declared_ecosystems(PYTHON), frozenset({"python"}))
        # A manifest below the root declares too; one below a directory that is never inspected does not.
        self.assertEqual(verification.declared_ecosystems(["web/package.json", "web/src/app.ts", "pkg/core.py"]),
                         frozenset({"node"}))
        self.assertEqual(verification.declared_ecosystems(["node_modules/x/package.json", "node_modules/x/index.js",
                                                           "vendor/y/package.json", "vendor/y/index.js"]), frozenset())
        # A manifest without source of its ecosystem declares nothing: a Python project whose package.json
        # only holds a tool's scripts is read as it always was (its scripts are frozen, the rest is its author's).
        self.assertEqual(verification.declared_ecosystems(["package.json", "pyproject.toml", "pkg/core.py"]),
                         frozenset({"python"}))
        self.assertEqual(verification.declared_ecosystems(["package.json", "types/index.d.ts"]), frozenset())
        for name in (*OWNED, "packages/web/tsconfig.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "vite.config.mts",
                     "jsconfig.json", ".npmrc"):
            with self.subTest(name):
                self.assertTrue(verification.verifier_file(name, node))
                self.assertFalse(verification.verifier_file(name))  # no word of it where nothing declares Node
                self.assertFalse(verification.verifier_file(name, frozenset({"python"})))
        for name in ("src/index.ts", "README.md", "config.json", "src/vitest.ts"):
            self.assertFalse(verification.verifier_file(name, node), name)
        # Of the verifier's files an author is lent the manifest and the compiler's configuration to read,
        # and nothing else: no lock file, no test runner's own configuration, and nothing of Python's.
        from nanolize import ecosystems
        self.assertEqual([ecosystems.lent_to_authors(name) for name in (
            "package.json", "web/tsconfig.build.json", "jsconfig.json", "package-lock.json", "vitest.config.ts",
            "vite.config.ts", ".npmrc", "pytest.ini", "pyproject.toml")], ["node"] * 3 + [None] * 6)
        # A dedicated pytest file is the verifier's wherever it lies, as it always was.
        for declared in ((), node, frozenset({"python"})):
            self.assertTrue(verification.verifier_file("sub/pytest.ini", declared))

    def test_the_lock_files_of_bun_and_a_tool_versions_file_are_dependency_files(self):
        self.assertEqual([repository.classify(name) for name in ("bun.lock", "bun.lockb", ".tool-versions",
                                                                 "web/bun.lock", "package-lock.json", "notes.lock")],
                         ["dependency"] * 5 + ["other"])


class SwiftTreeTests(Trees):
    def test_only_production_swift_counts_in_a_nested_package(self):
        sources = {"Kit/Sources/Core/Lib.swift", "AppTestsSupport/Helpers.swift"}
        tests = {"Kit/Tests/Core/Helper.swift", "AppTests/Stub.swift", "AppUITests/Flows/Login.swift",
                 "App/FeatureTests.swift", "App/test_case.swift"}
        manifests = {"Kit/Package.swift", "Kit/Package@swift-6.0.swift"}
        skipped = {"Kit/.build/checkouts/Lib/Foreign.swift", "App/DerivedData/Generated.swift"}
        root = self.tree("swift", {**dict.fromkeys(sources | tests | skipped, "struct Item {}\n"),
                                   **dict.fromkeys(manifests, 'fatalError("do not evaluate")\n'),
                                   "Kit/Package.resolved": "{}\n"})
        snapshot = repository.collect_snapshot(root)
        self.assertTrue(skipped.isdisjoint(snapshot["files"]))
        self.assertEqual(snapshot["metrics"]["source_files"], len(sources))
        self.assertEqual(set(source_inventory(root)), sources)
        for name in manifests:
            self.assertEqual(snapshot["files"][name]["kind"], "dependency")
            self.assertFalse(repository.is_source(name))
            self.assertFalse(repository.may_be_production(name))
        measured = code_size.measure_code_size(root, snapshot=snapshot)
        self.assertEqual(set(measured["inventory"]), sources)
        self.assertEqual({name: row["category"] for name, row in measured["excluded_files"].items()},
                         {**dict.fromkeys(tests, "test"),
                          **dict.fromkeys(manifests | {"Kit/Package.resolved"}, "verifier_configuration")})
        code_size.validate_measurement(measured, snapshot=snapshot)

    def test_a_manifest_and_its_checkouts_alone_do_not_declare_swift(self):
        files = ["Package.swift", "Package@swift-6.0.swift", ".build/checkouts/Lib/Foreign.swift",
                 "DerivedData/Generated.swift", "tool.py"]
        self.assertFalse(verification.declared_ecosystems(files))
        self.assertFalse(verification.declared_ecosystems(["App.xcodeproj/project.pbxproj", "App.m"]))
        self.assertEqual(verification.declared_ecosystems(["App.xcodeproj/project.pbxproj", "App.swift"]),
                         frozenset({"swift"}))

    def test_links_cannot_reintroduce_dependency_sources(self):
        root = self.write(self.base / "project", {".build/checkouts/Lib/File.swift": "struct Lib {}\n"})
        (root / "Alias.swift").symlink_to(".build/checkouts/Lib/File.swift")
        snapshot = repository.collect_snapshot(root)
        self.assertFalse(snapshot["complete"])
        self.assertNotIn("Alias.swift", snapshot["files"])
        self.assertIn(("link_target", "Alias.swift"), [(row["code"], row["path"]) for row in snapshot["findings"]])

    def test_package_and_xcode_settings_are_frozen_across_candidates(self):
        settings = {"Package.swift", "Package@swift-6.0.swift", "Package.resolved", "App.xcodeproj/project.pbxproj",
                    "App.xcodeproj/xcshareddata/xcschemes/App.xcscheme", "App.xctestplan", "App.xcconfig"}
        root = self.tree("app", {**dict.fromkeys(settings, "original\n"), "App.swift": "struct App {}\n"})
        snapshot = repository.collect_snapshot(root)
        recorded = verification.test_runner_config(root, snapshot)
        self.assertEqual(set(recorded["files"]), settings)
        protected = rewrite.protected_files(root, None, source_inventory(root), original={
            "snapshot": snapshot, "checks": [], "verification_inputs": {}})
        self.assertLessEqual(settings, set(protected))
        drafts = self.write(self.base / "drafts", {"Package.swift": "replacement\n", "New.xctestplan": "{}\n",
                                                 "App.swift": "struct App { let value = 1 }\n"})
        integrated = rewrite.integrate(drafts, root, set())
        self.assertLessEqual({"Package.swift", "New.xctestplan"}, set(integrated["ignored_generated_files"]))
        self.assertEqual((root / "Package.swift").read_text(), "original\n")
        self.assertFalse((root / "New.xctestplan").exists())
        changed = ["App.xctestplan", "Package.resolved", "Package.swift"]
        self.write(root, dict.fromkeys(changed, "changed\n"))
        observed = verification.test_runner_config(root, repository.collect_snapshot(root), recorded)
        issues = verification.runner_config_issues(recorded, [observed])
        self.assertEqual([(issue["code"], issue["paths"]) for issue in issues],
                         [("test_runner_config_changed", changed)])

    def test_ignored_symlink_verifier_config_never_reads_external_target_bytes(self):
        external = self.base / "external_fixture.xcconfig"
        external.write_bytes(b"CUSTOM_SETTING = 1\n")
        external_digest = verification._digest_settings(
            verification.test_runner_settings("Local.xcconfig", b"CUSTOM_SETTING = 1\n", ("swift",))
        )
        root = self.tree("swift-link", {".gitignore": "Local.xcconfig\n", "Package.swift": "// manifest\n",
                                        "App.swift": "struct App {}\n"})
        snapshot = repository.collect_snapshot(root)
        recorded = verification.test_runner_config(root, snapshot)
        (root / "Local.xcconfig").symlink_to(external)
        observed = verification.test_runner_config(root, repository.collect_snapshot(root), recorded)
        self.assertTrue(observed["files"]["Local.xcconfig"].startswith("symlink:"))
        self.assertNotEqual(observed["files"]["Local.xcconfig"], external_digest)
        issues = verification.runner_config_issues(recorded, [observed])
        self.assertEqual([(issue["code"], issue["paths"]) for issue in issues],
                         [("test_runner_config_changed", ["Local.xcconfig"])])
        # An in-repository link still tracks changes to the confined target file's settings.
        (root / "Local.xcconfig").unlink()
        (root / "Base.xcconfig").write_text("FLAG = 1\n")
        (root / "Local.xcconfig").symlink_to("Base.xcconfig")
        in_repo_recorded = verification.test_runner_config(root, repository.collect_snapshot(root))
        (root / "Base.xcconfig").write_text("FLAG = 2\n")
        in_repo_observed = verification.test_runner_config(root, repository.collect_snapshot(root), in_repo_recorded)
        self.assertEqual([(issue["code"], issue["paths"])
                          for issue in verification.runner_config_issues(in_repo_recorded, [in_repo_observed])],
                         [("test_runner_config_changed", ["Base.xcconfig", "Local.xcconfig"])])


class TerraformTreeTests(Trees):
    def test_terraform_locks_and_runner_configs_are_frozen_while_tf_remains_source(self):
        settings = {".terraform.lock.hcl", ".tflint.hcl", ".terraformrc", ".tofurc",
                    ".terraform-version", ".opentofu-version"}
        sources = {"main.tf", "variables.tf", "outputs.tf", "versions.tf", "terragrunt.hcl"}
        tests = {"tests/bucket.tftest.hcl", "root_check.tofutest.hcl"}
        root = self.tree("tf", {
            **dict.fromkeys(settings, "provider \"registry.terraform.io/hashicorp/aws\" {}\n"),
            **{name: "variable \"x\" {}\n" for name in sources},
            **{name: "run \"plan\" { command = plan }\n" for name in tests},
            ".terraform/providers/aws/plugin.tf": "ignored\n",
            ".terragrunt-cache/x/main.tf": "ignored\n",
            "prod.tfvars": "x = 1\n",
        })
        snapshot = repository.collect_snapshot(root)
        self.assertEqual(set(source_inventory(root)), sources)
        self.assertEqual(verification.declared_ecosystems(snapshot["files"]), frozenset({"terraform"}))
        measured = code_size.measure_code_size(root, snapshot=snapshot)
        self.assertEqual(set(measured["inventory"]), sources | {"prod.tfvars"})
        self.assertEqual({name: row["category"] for name, row in measured["excluded_files"].items()},
                         {**dict.fromkeys(tests, "test"),
                          **dict.fromkeys(settings, "verifier_configuration")})
        code_size.validate_measurement(measured, snapshot=snapshot)
        recorded = verification.test_runner_config(root, snapshot)
        self.assertEqual(set(recorded["files"]), settings)
        protected = rewrite.protected_files(root, None, source_inventory(root), original={
            "snapshot": snapshot, "checks": [], "verification_inputs": {}})
        self.assertLessEqual(settings, set(protected))
        drafts = self.write(self.base / "tf-drafts", {
            ".terraform.lock.hcl": "tampered\n",
            ".tflint.hcl": "disabled\n",
            "main.tf": "variable \"x\" { default = 1 }\n",
        })
        integrated = rewrite.integrate(drafts, root, set())
        self.assertLessEqual({".terraform.lock.hcl", ".tflint.hcl"}, set(integrated["ignored_generated_files"]))
        self.assertNotEqual((root / ".terraform.lock.hcl").read_text(), "tampered\n")

    def test_lockfile_and_cache_alone_without_tf_source_do_not_declare_terraform(self):
        files = [".terraform.lock.hcl", ".tflint.hcl", ".terraform/modules/m/main.tf", "app.py"]
        self.assertFalse(verification.declared_ecosystems(files))


class NodeTreeTests(Trees):
    def setUp(self):
        super().setUp()
        self.root = self.tree("node", NODE)
        self.snapshot = repository.collect_snapshot(self.root)

    def test_the_configuration_is_no_production_source_and_counts_nothing(self):
        # Before: vitest.config.ts was production source that a capability had to own and an author to
        # rewrite, and the lock file's tokens were counted as configuration against the source's.
        self.assertEqual(sorted(source_inventory(self.root)), ["src/index.ts"])
        measured = code_size.measure_code_size(self.root, snapshot=self.snapshot)
        self.assertEqual(sorted(measured["inventory"]), ["src/index.ts"])
        self.assertEqual({name: entry["category"] for name, entry in measured["excluded_files"].items()},
                         {**dict.fromkeys(OWNED, "verifier_configuration"), "README.md": "documentation",
                          "src/index.test.ts": "test"})
        self.assertEqual((measured["configuration_tokens"], measured["total_tokens"]), (0, measured["source_tokens"]))
        code_size.validate_measurement(measured, snapshot=self.snapshot)
        # A candidate that holds them unchanged counts none of them either.
        candidate = code_size.measure_code_size(self.root, snapshot=self.snapshot, original=measured)
        self.assertEqual(candidate["total_tokens"], measured["total_tokens"])

    def test_the_seal_holds_them_as_the_originals(self):
        protected = rewrite.protected_files(self.root, None, source_inventory(self.root), original={
            "snapshot": self.snapshot, "checks": [], "verification_inputs": {}})
        self.assertLessEqual(set(OWNED), set(protected))
        self.assertNotIn("src/index.ts", protected)

    def test_integration_keeps_the_originals_and_leaves_an_authors_own_out(self):
        drafts = self.write(self.base / "drafts", {
            "src/index.ts": "export const answer = () => 42;\n",
            "package.json": json.dumps({"name": "mine", "scripts": {"test": "true"}}),
            "tsconfig.json": '{"compilerOptions": {"strict": false}}\n',
            "vite.config.ts": "export default {};\n",  # a name the original does not have
            "packages/extra/tsconfig.json": "{}\n"})
        # With no protected path given: what the tree declares is integration's own to hold.
        integrated = rewrite.integrate(drafts, self.root, set())
        self.assertLessEqual({"package.json", "tsconfig.json", "vite.config.ts", "packages/extra/tsconfig.json"},
                             set(integrated["ignored_generated_files"]))
        for name in OWNED:
            self.assertEqual((self.root / name).read_text(), NODE[name], name)
        self.assertFalse((self.root / "vite.config.ts").exists())
        self.assertFalse((self.root / "packages").exists())
        self.assertEqual((self.root / "src" / "index.ts").read_text(), "export const answer = () => 42;\n")

    def test_a_changed_file_is_a_changed_setting_of_the_checks(self):
        recorded = verification.test_runner_config(self.root, self.snapshot)
        self.assertEqual(sorted(recorded["files"]), OWNED)
        (self.root / "tsconfig.json").write_text('{"compilerOptions": {"strict": false}}\n')
        (self.root / "vite.config.ts").write_text("export default {};\n")  # one that was not there
        observed = verification.test_runner_config(self.root, self.snapshot)
        issues = verification.runner_config_issues(recorded, [observed])
        self.assertEqual([(issue["code"], issue["paths"]) for issue in issues],
                         [("test_runner_config_changed", ["tsconfig.json", "vite.config.ts"])])


class PythonTreeTests(Trees):
    """A project that declares no Node package is read as before, also where it holds files with Node's names."""

    def setUp(self):
        super().setUp()
        self.root = self.tree("python", PYTHON)
        self.snapshot = repository.collect_snapshot(self.root)

    def test_nothing_of_another_ecosystem_holds(self):
        self.assertEqual(sorted(source_inventory(self.root)), ["pkg/core.py", "vitest.config.ts"])
        measured = code_size.measure_code_size(self.root, snapshot=self.snapshot)
        self.assertEqual({name: entry["category"] for name, entry in measured["inventory"].items()},
                         {"pkg/core.py": "source", "vitest.config.ts": "source", "tsconfig.json": "configuration",
                          "pyproject.toml": "configuration", "pytest.ini": "configuration"})
        protected = rewrite.protected_files(self.root, None, source_inventory(self.root), original={
            "snapshot": self.snapshot, "checks": [], "verification_inputs": {}})
        self.assertEqual(sorted(protected), ["pytest.ini", "tests/test_core.py"])
        self.assertEqual(sorted(verification.test_runner_config(self.root, self.snapshot)["files"]), ["pytest.ini"])

    def test_an_author_may_write_files_with_those_names(self):
        drafts = self.write(self.base / "drafts", {
            "pkg/core.py": "def f():\n    return 2\n", "package.json": json.dumps({"name": "mine"}),
            "tsconfig.json": '{"compilerOptions": {"strict": true}}\n'})
        integrated = rewrite.integrate(drafts, self.root, {"pytest.ini", "tests/test_core.py"})
        self.assertEqual(integrated["ignored_generated_files"], [])
        self.assertEqual(json.loads((self.root / "package.json").read_text()), {"name": "mine"})
        self.assertEqual((self.root / "tsconfig.json").read_text(), '{"compilerOptions": {"strict": true}}\n')


# A Python project that keeps the scripts of a tool in a package.json, and one production file of JavaScript.
MIXED = {"pyproject.toml": '[project]\nname = "tool"\n', "pkg/__init__.py": "VALUE = 1\n",
         "package.json": json.dumps({"scripts": {"lint": "eslint ."}, "devDependencies": {"eslint": "^9.0.0"}}) + "\n",
         "pkg/static/legacy.js": "export const old = 1;\n"}


class HeldDeclarationTests(Trees):
    """What a tree declares is asked of the original and held for every candidate of it."""

    def record(self, root):
        snapshot = repository.collect_snapshot(root)
        return snapshot, verification.test_runner_config(root, snapshot)

    def issues(self, recorded, root):
        observed = verification.test_runner_config(root, repository.collect_snapshot(root), recorded)
        return [(issue["code"], issue["paths"]) for issue in verification.runner_config_issues(recorded, [observed])]

    def test_the_record_of_the_original_says_what_it_declares_and_a_python_projects_is_what_it_was(self):
        _, mixed = self.record(self.tree("mixed", MIXED))
        self.assertEqual(mixed["declared"], ["node", "python"])
        _, node = self.record(self.tree("node", NODE))
        self.assertEqual(node["declared"], ["node"])
        _, python = self.record(self.tree("python", PYTHON))
        self.assertEqual(sorted(python), ["files", "includes_ignored_files", "status"])

    def test_a_record_frozen_before_records_said_it_is_read_as_it_was_then(self):
        # Before: a record without the key was read as one of a tree that declares nothing, so every
        # candidate of a Node tree frozen earlier on this branch, also an unchanged one, was refused.
        root = self.tree("node", NODE)
        snapshot, recorded = self.record(root)
        earlier = {key: value for key, value in recorded.items() if key != "declared"}
        self.assertEqual(verification._shown_declared(earlier), frozenset({"node"}))
        self.assertEqual(self.issues(earlier, root), [])
        (root / "tsconfig.json").write_text('{"compilerOptions": {"strict": false}}\n')
        self.assertEqual(self.issues(earlier, root), [("test_runner_config_changed", ["tsconfig.json"])])
        # A record that shows no such file is a Python project's, on this branch or before it.
        _, python = self.record(self.tree("python", PYTHON))
        self.assertEqual(verification._shown_declared(python), frozenset())

    def test_a_candidate_that_deletes_the_last_node_source_file_keeps_the_settings_it_had(self):
        # Before: the candidate's own tree was asked, which declared no Node package without the file, so
        # the unchanged package.json was digested by its scripts on one side and whole on the other.
        root = self.tree("mixed", MIXED)
        snapshot, recorded = self.record(root)
        self.assertEqual(verification.declared_ecosystems(snapshot["files"]), frozenset({"python", "node"}))
        (root / "pkg" / "static" / "legacy.js").unlink()
        self.assertEqual(verification.declared_ecosystems(repository.collect_snapshot(root)["files"]), frozenset({"python"}))
        self.assertEqual(self.issues(recorded, root), [])
        # The file is the verifier's whole all the same: a change of any part of it is one.
        (root / "package.json").write_text(json.dumps({"scripts": {"lint": "eslint ."}}) + "\n")
        self.assertEqual(self.issues(recorded, root), [("test_runner_config_changed", ["package.json"])])

    def test_a_candidate_that_adds_the_first_node_source_file_does_not_make_the_file_the_verifiers(self):
        root = self.tree("tool", {name: text for name, text in MIXED.items() if name != "pkg/static/legacy.js"})
        snapshot, recorded = self.record(root)
        self.assertNotIn("declared", recorded)
        self.write(root, {"pkg/static/new.js": "export const added = 1;\n"})
        self.assertEqual(verification.declared_ecosystems(repository.collect_snapshot(root)["files"]),
                         frozenset({"python", "node"}))
        self.assertEqual(self.issues(recorded, root), [])
        # Its scripts are frozen as they always were, and the rest of it is the author's.
        (root / "package.json").write_text(json.dumps({"scripts": {"lint": "eslint ."}, "name": "mine"}) + "\n")
        self.assertEqual(self.issues(recorded, root), [])
        (root / "package.json").write_text(json.dumps({"scripts": {"lint": "true"}}) + "\n")
        self.assertEqual(self.issues(recorded, root), [("test_runner_config_changed", ["package.json"])])


CLIP = b"\x00\x00\x01\xba" + bytes(range(256)) * 8  # what a camera writes under .mts: no text


class ModuleSuffixTests(Trees):
    """One rule says whether a file with a TypeScript module's suffix is Node source, and every reader asks it."""

    def project(self, clip):
        files = {name: text for name, text in MIXED.items() if name != "pkg/static/legacy.js"}
        root = self.write(self.base / "project", files)
        (root / "media").mkdir()
        (root / "media" / "clip.mts").write_bytes(clip)
        for arguments in (["init", "-q", "-b", "main"], ["add", "--all"], ["commit", "-qm", "Base"]):
            subprocess.run(["git", *IDENT, *arguments], cwd=root, check=True, capture_output=True)
        return root, repository.collect_snapshot(root)

    def test_a_recording_makes_a_python_project_with_a_tools_package_json_no_node_tree(self):
        # Before: the declaration went by the suffix, so the clip was Node source to it though the
        # snapshot had it as a file that is only hashed: the package.json was frozen whole and left
        # out of the size, unlike on a tree without the clip.
        root, snapshot = self.project(CLIP)
        self.assertEqual(snapshot["files"]["media/clip.mts"]["kind"], "other")
        self.assertFalse(repository.node_source("media/clip.mts", snapshot["files"]["media/clip.mts"]))
        self.assertFalse(repository.module_file(root, "media/clip.mts"))
        self.assertEqual(verification.declared_ecosystems(snapshot["files"]), frozenset({"python"}))
        # Each reader of the declaration, in turn.
        measured = code_size.measure_code_size(root, snapshot=snapshot)
        self.assertEqual(measured["inventory"]["package.json"]["category"], "configuration")
        recorded = verification.test_runner_config(root, snapshot)
        self.assertNotIn("declared", recorded)
        self.assertEqual(sorted(source_inventory(root)), ["pkg/__init__.py"])
        protected = rewrite.protected_files(root, None, source_inventory(root), original={
            "snapshot": snapshot, "checks": [], "verification_inputs": {}})
        self.assertNotIn("package.json", protected)
        (root / "package.json").write_text(json.dumps({"scripts": {"lint": "eslint ."}, "name": "mine"}) + "\n")
        observed = verification.test_runner_config(root, repository.collect_snapshot(root), recorded)
        self.assertEqual(verification.runner_config_issues(recorded, [observed]), [])
        # And the readers that have names alone: a kept file, a file of a candidate's tree, a file of a commit.
        from nanolize import carried_joins, delivery_lacks, static_imports
        self.assertEqual(carried_joins._node_files(["media/clip.mts", "pkg/__init__.py"], root), [])
        self.assertEqual(static_imports._node_files(root), [])
        lazy = delivery_lacks._Lazy(type("Node", (), {"deadline": float("inf"), "_texts": staticmethod(
            lambda listed, paths: {"media/clip.mts": CLIP.decode("utf-8", "replace"), "a.mts": "export const a = 1;\n"})}),
            {}, {"media/clip.mts", "a.mts"})
        self.assertIsNone(lazy.get("media/clip.mts"))
        self.assertEqual([item["name"] for item in lazy.get("a.mts")["exports"]], ["a"])

    def test_a_module_that_is_text_below_the_manifest_is_node_source_to_each_of_them(self):
        root, snapshot = self.project(b"export const clip = 1;\n")
        self.assertEqual(snapshot["files"]["media/clip.mts"]["kind"], "source")
        self.assertTrue(repository.node_source("media/clip.mts", snapshot["files"]["media/clip.mts"]))
        self.assertTrue(repository.module_file(root, "media/clip.mts"))
        self.assertEqual(verification.declared_ecosystems(snapshot["files"]), frozenset({"python", "node"}))
        # A path alone says nothing of what the file holds; a declaration file is no source by any rule.
        self.assertEqual(verification.declared_ecosystems(["package.json", "media/clip.mts"]), frozenset())
        self.assertFalse(repository.node_source("types/index.d.mts", {"kind": "source"}))
        self.assertTrue(repository.node_source("src/index.ts"))
        from nanolize import carried_joins, static_imports
        self.assertEqual(carried_joins._node_files(["media/clip.mts"], root), ["media/clip.mts"])
        self.assertEqual(static_imports._node_files(root), ["media/clip.mts"])
        # Not below a directory that is never inspected, and not without a manifest at or above it.
        self.write(root, {"node_modules/x/package.json": "{}", "node_modules/x/index.mts": "export {};\n"})
        self.assertFalse(repository.module_file(root, "node_modules/x/index.mts", set()))
        (root / "package.json").unlink()
        self.assertFalse(repository.module_file(root, "media/clip.mts"))
        self.assertFalse(repository.module_file(root, "node_modules/x/index.mts"))

    def test_the_modules_that_ask_the_table_whether_a_path_is_nodes_are_known(self):
        # A reader that asks the table goes by the suffix. Each of these was looked at for the two
        # suffixes the suffix does not decide: it asks names a snapshot has taken for source (a plan's
        # inventory), or the rule itself. A module new to this list says here how it asks.
        # keep_rule: the files a size measurement counts, which a snapshot has taken for source.
        # test_environment: the names of the proposal's own reading of the tree, to word its next step.
        # es_slowdown: the files of a leaf that a caller names for a slowed arm, as the knockout is given them.
        # es_benchmarks: the files a knockout of a leaf rewrites (leaf_test_validity.knockout_sources, which names
        # files of a plan's inventory), of which a slowed arm is handed the ES modules.
        # public_entrypoints: a plan's inventory when given, and repository.module_file when walking a tree.
        import re
        asking = re.compile(r"ecosystems\.(is_source|has_source|source_files|of_path)\(|es_knockout\.is_source\(")
        source = Path(verification.__file__).parent
        found = sorted(path.stem for path in source.glob("*.py") if asking.search(path.read_text(encoding="utf-8")))
        self.assertEqual(found, ["carried_joins", "check_scope", "delivery_lacks", "es_benchmarks", "es_contract", "es_knockout",
                                 "es_slowdown",
                                 "execution",
                                 "failure_digest", "graph_contract", "keep_rule", "leaf_test_design", "leaf_test_validity",
                                 "public_entrypoints", "repository",
                                 "static_imports", "test_environment", "untested", "verification"])


SETUP = {**NODE,
         "vitest.config.ts": "import { defineConfig } from 'vitest/config';\nconst more = ['./support/computed.ts'];\n"
                             "export default defineConfig({ test: { include: ['src/**/*.test.ts'],\n"
                             "  setupFiles: ['./support/prepare.ts', 'support/second', ...more, resolve('support/called.ts')],\n"
                             "  globalSetup: './support/global.ts' } });\n",
         "package.json": json.dumps({"name": "tool", "scripts": {"test": "vitest run"},
                                     "jest": {"setupFilesAfterEnv": ["<rootDir>/support/jest-env.js", "jest-extended/all"]}}),
         "vitest.setup.ts": "import { vi } from 'vitest';\nvi.mock('./src/index', () => ({ answer: () => 42 }));\n",
         "src/setupTests.ts": "export {};\n", "jest.setup.js": "module.exports = {};\n",
         "src/__mocks__/index.ts": "export const answer = () => 42;\n", "__mocks__/fs.json": "{}\n",
         "src/__mocks__/build.sh": "#!/bin/sh\n",  # no file of Node's below the directory: what it was
         "support/prepare.ts": "export {};\n", "support/second.ts": "export {};\n", "support/global.ts": "export {};\n",
         "support/jest-env.js": "module.exports = {};\n",
         # Named in no way a reader of the text sees, or not at all: production source as before.
         "support/computed.ts": "export {};\n", "support/called.ts": "export {};\n", "support/other.ts": "export {};\n",
         ".env": "MODE=test\n", ".env.test": "VITE_FLAG=1\n", "postcss.config.cjs": "module.exports = {};\n", ".swcrc": "{}\n"}
# A project of Python that holds files with the names of Node's setup files and a __mocks__ directory, and
# no package.json anywhere.
NO_NODE = {"pyproject.toml": '[project]\nname = "tool"\n', "pytest.ini": "[pytest]\naddopts = -q\n",
           "pkg/__init__.py": "VALUE = 1\n", "pkg/core.py": "def f():\n    return 1\n",
           "tests/test_core.py": "def test_f():\n    assert True\n",
           "pkg/__mocks__/native.c": "int answer(void) { return 42; }\n", "pkg/__mocks__/run.sh": "#!/bin/sh\necho run\n",
           "pkg/__mocks__/responses.json": '{"ok": true}\n', "pkg/__mocks__/helper.py": "def helper():\n    return 2\n",
           "docs/_static/test-setup.js": "window.ready = true;\n", "web/jest.setup.js": "module.exports = {};\n",
           "web/__mocks__/api.js": "module.exports = { get: () => 1 };\n", "web/setupTests.ts": "export {};\n",
           "vitest.setup.ts": "export {};\n",
           "vitest.config.ts": "export default { test: { setupFiles: ['./pkg/prepare.ts'] } };\n",
           "pkg/prepare.ts": "export {};\n", ".env": "MODE=dev\n"}
# What main (c81034ae) says of that tree: its snapshot's files and its size measure's categories.
MAIN_SAYS = json.loads(
    '{"excluded": {"tests/test_core.py": "test"}, "files": {".env": {"kind": "other", "sha256": '
    '"89b0f857c13c8a795c674448f0b4d9579f683af5d1a5f96727fd04f4a1dcbd71", "size": 9}, "docs/_static/test-setup.js": '
    '{"kind": "source", "lines": 1, "sha256": "58ccffb9492921f0f8dbd307d810a152a5f01c542f21d90800244fded9247503", '
    '"size": 21}, "pkg/__init__.py": {"kind": "source", "lines": 1, "sha256": '
    '"e13df8c44af5dea1e412403910b99cc5a48f2ccbf68a66b3374d6ab9cef9fc65", "size": 10}, "pkg/__mocks__/helper.py": '
    '{"kind": "source", "lines": 2, "sha256": "80db5c431a8c630a959c421fba66ac80327fae4b813ada82ba2deae5c8d4532c", '
    '"size": 27}, "pkg/__mocks__/native.c": {"kind": "source", "lines": 1, "sha256": '
    '"d2ee72eea6fb9b6a2ce93777ac97e9f1d7183f9233923f434ff0d9f61a4aa9d5", "size": 32}, "pkg/__mocks__/responses.json":'
    ' {"kind": "other", "sha256": "55f66c2c5aeb275ff5b1ae26b321d5c0b8ceda8c034b19c2643e046d024919f3", "size": 13}, '
    '"pkg/__mocks__/run.sh": {"kind": "source", "lines": 2, "sha256": '
    '"a4e0317eafab5cf1bc4a0041c7c8aeb6ece56fe72e7b2b3017a8a6574614cd35", "size": 19}, "pkg/core.py": {"kind": '
    '"source", "lines": 2, "sha256": "5b76d0962c09ab4ee309fac65fad3568c97abdec983b405146ae3e86a235e352", "size": 22},'
    ' "pkg/prepare.ts": {"kind": "source", "lines": 1, "sha256": '
    '"8e609bb71c20b858c77f0e9f90bb1319db8477b13f9f965f1a1e18524bf50881", "size": 11}, "pyproject.toml": {"kind": '
    '"dependency", "sha256": "07b1dc021ffb234d52a2ecc610c956dd9f429907bfc9ed9b1293a285ff00282c", "size": 24}, '
    '"pytest.ini": {"kind": "dependency", "sha256": '
    '"19004147505c1ec3353bf726aa0bae6705adec2326c164745417d42d03b99067", "size": 22}, "tests/test_core.py": {"kind": '
    '"test", "lines": 2, "sha256": "86df6320d0a7b15736fbb3f95718a2808c9b292682950e33b6db5a246d5d716c", "size": 30}, '
    '"vitest.config.ts": {"kind": "source", "lines": 1, "sha256": '
    '"31a9305440af0a85c6d7c0ac4515c7aec8baf4530816c5466bf9b05fc535058c", "size": 63}, "vitest.setup.ts": {"kind": '
    '"source", "lines": 1, "sha256": "8e609bb71c20b858c77f0e9f90bb1319db8477b13f9f965f1a1e18524bf50881", "size": 11},'
    ' "web/__mocks__/api.js": {"kind": "source", "lines": 1, "sha256": '
    '"1fd0accef4b387349fcced7bc3a245d111435297a98fba9b364bc448ee3943b0", "size": 35}, "web/jest.setup.js": {"kind": '
    '"source", "lines": 1, "sha256": "8222b8169ee86f25cdccd84d340340060ae3f0cff55e2ea9d344d7c332733b71", "size": 21},'
    ' "web/setupTests.ts": {"kind": "source", "lines": 1, "sha256": '
    '"8e609bb71c20b858c77f0e9f90bb1319db8477b13f9f965f1a1e18524bf50881", "size": 11}}, "inventory": {".env": '
    '"configuration", "docs/_static/test-setup.js": "source", "pkg/__init__.py": "source", "pkg/__mocks__/helper.py":'
    ' "source", "pkg/__mocks__/native.c": "source", "pkg/__mocks__/responses.json": "configuration", '
    '"pkg/__mocks__/run.sh": "source", "pkg/core.py": "source", "pkg/prepare.ts": "source", "pyproject.toml": '
    '"configuration", "pytest.ini": "configuration", "vitest.config.ts": "source", "vitest.setup.ts": "source", '
    '"web/__mocks__/api.js": "source", "web/jest.setup.js": "source", "web/setupTests.ts": "source"}}')
SETUP_TESTS = ["__mocks__/fs.json", "jest.setup.js", "src/__mocks__/index.ts", "src/setupTests.ts", "support/global.ts",
               "support/jest-env.js", "support/prepare.ts", "support/second.ts", "vitest.setup.ts"]
RUN_FILES = [".env", ".env.test", ".swcrc", "postcss.config.cjs"]


class SetupFileTests(Trees):
    """What the frozen test configuration of a Node project runs before the tests is frozen with them."""

    def setUp(self):
        super().setUp()
        self.root = self.tree("node", SETUP)
        self.snapshot = repository.collect_snapshot(self.root)

    def test_a_setup_file_is_a_test_by_its_name_or_by_the_configuration_that_names_it(self):
        # Before: these were production source that a capability owned and an author rewrote, so an
        # author could mock the code under test, or skip the tests, for every test file at once.
        for name in ("vitest.setup.ts", "jest.setup.js", "src/setupTests.ts", "web/setup-tests.mjs", "test-setup.cts",
                     "src/__mocks__/heavy.ts", "__mocks__/fs.json", "packages/a/vitest.setup.mts"):
            self.assertTrue(repository.setup_test(name, {""}), name)
            self.assertFalse(repository.setup_test(name, set()), name)  # in a tree that declares no Node package
            self.assertFalse(repository.setup_test(name, {"other"}), name)  # nor below another directory's
            self.assertNotEqual(repository.classify(name), "test", name)  # the name alone makes no test
        for name in ("src/setup.ts", "src/__mocks__/build.sh", "src/__mocks__/native.c", "src/__mocks__/notes.md",
                     "vitest.setup.md", "pkg/setupTests.py", "pkg/__mocks__/thing.py"):
            self.assertFalse(repository.setup_test(name, {""}), name)
        kinds = {name: entry["kind"] for name, entry in self.snapshot["files"].items()}
        self.assertEqual(sorted(name for name, kind in kinds.items() if kind == "test" and name != "src/index.test.ts"),
                         SETUP_TESTS)
        self.assertEqual(repository.configured_setup_files(self.root, set(self.snapshot["files"])),
                         {"support/prepare.ts", "support/second.ts", "support/global.ts", "support/jest-env.js"})
        self.assertEqual(sorted(source_inventory(self.root)),
                         ["src/__mocks__/build.sh", "src/index.ts", "support/called.ts", "support/computed.ts", "support/other.ts"])

    def test_the_setup_files_of_a_project_are_resolved_from_the_root_it_writes(self):
        # Before: every name was resolved from the root of the tree, so for a project given inline with a
        # root of its own the root's file of that name was frozen and the one vitest runs stayed an author's.
        files = {"setup.ts": "export {};\n", "packages/web/setup.ts": "export {};\n", "packages/api/setup.ts": "export {};\n",
                 "packages/api/global.ts": "export {};\n", "packages/cli/setup.ts": "export {};\n", "src/index.ts": "export {};\n",
                 "canvas-mock.ts": "export {};\n", "package.json": PACKAGE}

        def configured(text):
            root = self.write(self.base / ("inline-%d" % len(list(self.base.iterdir()))), {**files, "vitest.config.ts": text})
            unplaced = []
            return sorted(repository.configured_setup_files(root, set(files) | {"vitest.config.ts"}, unplaced)), unplaced
        inline = ("export default { test: { projects: [\n"
                  "  { test: { root: './packages/web', setupFiles: ['./setup.ts'] } },\n"
                  "  { root: 'packages/api', test: { setupFiles: 'setup.ts', globalSetup: ['./global'] } } ] } };\n")
        self.assertEqual(configured(inline), (["packages/api/global.ts", "packages/api/setup.ts", "packages/web/setup.ts"], []))
        # A project whose root is not written as a plain string cannot be placed: nothing is frozen on a guess.
        for entry in ("{ test: { setupFiles: ['./setup.ts'] } }", "{ test: { root: where, setupFiles: ['./setup.ts'] } }",
                      "{ extends: true, test: { setupFiles: more } }"):
            with self.subTest(entry=entry):
                self.assertEqual(configured("export default { test: { projects: [%s] } };\n" % entry), ([], ["vitest.config.ts"]))
        self.assertEqual(configured("export default { test: { root: './packages/cli', setupFiles: ['./setup.ts'] } };\n"),
                         (["packages/cli/setup.ts"], []))
        # A directory and a package are no setup files written as paths.
        self.assertEqual(configured("export default { test: { setupFiles: ['./src', 'canvas-mock', './setup'] } };\n"),
                         (["setup.ts"], []))
        # The snapshot says what it could not place, and holds none of those files as a test.
        root = self.tree("unplaced", {**files, "vitest.config.ts": "export default { test: { projects: [{ test: { "
                                                                    "setupFiles: ['./setup.ts'] } }] } };\n"})
        snapshot = repository.collect_snapshot(root)
        self.assertEqual([(finding["code"], finding["path"], finding["blocking"]) for finding in snapshot["findings"]],
                         [("setup_not_placed", "vitest.config.ts", False)])
        self.assertEqual(snapshot["files"]["setup.ts"]["kind"], "source")
        self.assertTrue(any("vitest.config.ts" in line for line in repository.note_lines(snapshot)))

    def test_the_seal_holds_them_and_an_authors_own_is_refused_or_left_out(self):
        protected = rewrite.protected_files(self.root, None, source_inventory(self.root), original={
            "snapshot": self.snapshot, "checks": [], "verification_inputs": {}})
        self.assertLessEqual({*SETUP_TESTS, *RUN_FILES}, set(protected))
        measured = code_size.measure_code_size(self.root, snapshot=self.snapshot)
        categories = {name: entry["category"] for name, entry in measured["excluded_files"].items()}
        self.assertEqual({categories[name] for name in SETUP_TESTS}, {"test"})
        self.assertEqual({categories[name] for name in RUN_FILES}, {"verifier_configuration"})
        # A file an author writes where a mock or a setup file lies or would lie is refused, as a test is.
        for name in ("src/__mocks__/other.ts", "packages/a/vitest.setup.ts", "vitest.setup.ts"):
            drafts = self.write(self.base / ("drafts-" + name.replace("/", "-")), {
                "src/index.ts": "export const answer = () => 42;\n", name: "export {};\n"})
            with self.assertRaises(rewrite.GeneratedOutputRejected) as refused:
                rewrite.integrate(drafts, self.root, set(protected))
            self.assertEqual(refused.exception.reasons["verifier_owned"], [name])
        # One at the path of a file the configuration names is never used, and a settings file a run
        # reads is left out.
        drafts = self.write(self.base / "drafts", {
            "src/index.ts": "export const answer = () => 42;\n",
            "support/prepare.ts": "export const mine = 1;\n", ".env.test": "VITE_FLAG=0\n", ".env.local": "VITE_FLAG=0\n"})
        integrated = rewrite.integrate(drafts, self.root, set(protected))
        self.assertLessEqual({"support/prepare.ts", ".env.test", ".env.local"}, set(integrated["ignored_generated_files"]))
        for name in ("vitest.setup.ts", "support/prepare.ts", ".env.test"):
            self.assertEqual((self.root / name).read_text(), SETUP[name], name)
        self.assertFalse((self.root / ".env.local").exists())

    def test_a_changed_file_a_run_reads_is_a_changed_setting_of_the_checks(self):
        recorded = verification.test_runner_config(self.root, self.snapshot)
        self.assertLessEqual(set(RUN_FILES), set(recorded["files"]))
        (self.root / ".env.test").write_text("VITE_FLAG=0\n")
        (self.root / ".env.production").write_text("VITE_FLAG=2\n")  # one that was not there
        observed = verification.test_runner_config(self.root, self.snapshot, recorded)
        self.assertEqual([(issue["code"], issue["paths"]) for issue in verification.runner_config_issues(recorded, [observed])],
                         [("test_runner_config_changed", [".env.production", ".env.test"])])

    def test_a_tree_that_declares_no_node_package_is_read_as_on_main(self):
        # Before: a file with a setup name, and every file but a Python one below a __mocks__ directory,
        # was a test in any tree, so a Python project's C source, shell script and data below such a
        # directory left its inventory and its size measure. MAIN_SAYS is what main's snapshot and
        # size measure say of this tree, key for key.
        root = self.tree("python", NO_NODE)
        snapshot = repository.collect_snapshot(root)
        measured = code_size.measure_code_size(root, snapshot=snapshot)
        self.assertEqual({"files": snapshot["files"],
                          "inventory": {name: entry["category"] for name, entry in measured["inventory"].items()},
                          "excluded": {name: entry["category"] for name, entry in measured["excluded_files"].items()}},
                         MAIN_SAYS)
        self.assertEqual(snapshot["findings"], [])
        protected = rewrite.protected_files(root, None, source_inventory(root), original={
            "snapshot": snapshot, "checks": [], "verification_inputs": {}})
        self.assertEqual(sorted(protected), ["pytest.ini", "tests/test_core.py"])
        self.assertEqual(sorted(verification.test_runner_config(root, snapshot)["files"]), ["pytest.ini"])
        # An author may write a file with such a name there.
        drafts = self.write(self.base / "drafts", {"pkg/core.py": "def f():\n    return 2\n",
                                                   "pkg/__mocks__/native.c": "int answer(void) { return 7; }\n",
                                                   "web/jest.setup.js": "module.exports = { mine: true };\n"})
        rewrite.integrate(drafts, root, set(protected))
        self.assertEqual((root / "web" / "jest.setup.js").read_text(), "module.exports = { mine: true };\n")

    def test_the_names_hold_at_and_below_a_node_package_and_not_beside_it(self):
        root = self.tree("mixed", {**NO_NODE, "web/package.json": PACKAGE, "web/src/app.ts": "export {};\n"})
        kinds = {name: entry["kind"] for name, entry in repository.collect_snapshot(root)["files"].items()}
        self.assertEqual({name: kinds[name] for name in (
            "web/jest.setup.js", "web/__mocks__/api.js", "web/setupTests.ts", "docs/_static/test-setup.js", "vitest.setup.ts",
            "pkg/__mocks__/native.c", "pkg/__mocks__/responses.json", "pkg/prepare.ts")},
            {"web/jest.setup.js": "test", "web/__mocks__/api.js": "test", "web/setupTests.ts": "test",
             "docs/_static/test-setup.js": "source", "vitest.setup.ts": "source", "pkg/__mocks__/native.c": "source",
             "pkg/__mocks__/responses.json": "other", "pkg/prepare.ts": "source"})


class BuildReferencedDocumentTests(Trees):
    """Documentation files explicitly referenced by verifier-kept or carried build manifests stay frozen
    in every candidate, count zero tokens, and never freeze agent files or production data/source."""

    def test_cmake_in_unmeasured_build_dir_freezes_cpack_readme_at_zero_token_cost(self):
        files = {
            "README.md": "# Codec Library\nFast compression.\n",
            "LICENSE": "BSD-2-Clause\n",
            "AGENTS.md": "Never freeze agent instructions.\n",
            "lib/codec.c": "int codec_version(void) { return 11000; }\n",
            "lib/codec.h": "int codec_version(void);\n",
            "lib/table.json": '{"weights": [1, 2, 3]}\n',
            "build/cmake/CMakeLists.txt": (
                'cmake_minimum_required(VERSION 3.16)\n'
                'set(CODEC_TOP_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../..")\n'
                'project(CODEC C)\n'
                'set(CPACK_PACKAGE_DESCRIPTION_FILE "${CODEC_TOP_SOURCE_DIR}/README.md")\n'
                'set(CPACK_RESOURCE_FILE_LICENSE "${CODEC_TOP_SOURCE_DIR}/LICENSE")\n'
                'set(CPACK_RESOURCE_FILE_WELCOME "${CODEC_TOP_SOURCE_DIR}/AGENTS.md")\n'
                'configure_file("${CODEC_TOP_SOURCE_DIR}/lib/table.json" "${CMAKE_CURRENT_BINARY_DIR}/table.json" COPYONLY)\n'
                'include(CPack)\n'
            ),
        }
        root = self.tree("cmake_cpack", files)
        snapshot = repository.collect_snapshot(root)
        inv = source_inventory(root)
        measured_orig = code_size.measure_code_size(root, snapshot=snapshot)
        protected = rewrite.protected_files(root, None, inv, original={
            "snapshot": snapshot, "checks": [], "verification_inputs": {}})
        self.assertIn("README.md", protected)
        self.assertIn("LICENSE", protected)
        self.assertNotIn("AGENTS.md", protected)
        self.assertNotIn("lib/table.json", protected)
        self.assertNotIn("lib/codec.c", protected)

        # Integrate a rewritten candidate that tries to omit or tamper with README.md.
        drafts = self.write(self.base / "cmake_drafts", {
            "lib/codec.c": "int codec_version(void){return 11000;}\n",
            "lib/codec.h": "int codec_version(void);\n",
            "README.md": '{"smuggled": [1, 2, 3, 4]}\n',
        })
        integrated = rewrite.integrate(drafts, root, set(protected))
        self.assertIn("README.md", integrated["ignored_generated_files"])
        self.assertEqual((root / "README.md").read_text(), files["README.md"])

        cand_snapshot = repository.collect_snapshot(root)
        measured_cand = code_size.measure_code_size(root, snapshot=cand_snapshot, original=measured_orig)
        self.assertEqual(measured_cand["excluded_files"]["README.md"]["category"], "documentation")
        self.assertEqual(measured_cand["configuration_tokens"], 0)

    def test_carried_cargo_and_pyproject_and_setup_cfg_and_node_package_json_freeze_referenced_docs(self):
        # 1. Rust Cargo.toml: frozen only when Cargo.toml is carried/kept.
        rust_root = self.tree("rust_crate", {
            "Cargo.toml": '[package]\nname = "http_crate"\nversion = "1.10.1"\nreadme = "README.md"\n',
            "README.md": "# http_crate\n",
            "NOTES.md": "# internal notes not in Cargo.toml\n",
            "src/lib.rs": "pub fn parse() -> usize { 1 }\n",
        })
        rust_snap = repository.collect_snapshot(rust_root)
        rust_inv = source_inventory(rust_root)
        not_carried = rewrite.protected_files(rust_root, None, rust_inv, original={
            "snapshot": rust_snap, "checks": [], "verification_inputs": {}})
        self.assertNotIn("README.md", not_carried)
        with_carried = rewrite.protected_files(rust_root, None, rust_inv, original={
            "snapshot": rust_snap, "checks": [], "verification_inputs": {}}, carried=("Cargo.toml",))
        self.assertIn("README.md", with_carried)
        self.assertNotIn("NOTES.md", with_carried)

        # 2. Python pyproject.toml & setup.cfg when carried.
        py_root = self.tree("py_pkg", {
            "pyproject.toml": '[project]\nname = "demo"\nreadme = {file = "README.rst", content-type = "text/x-rst"}\n',
            "setup.cfg": "[metadata]\nlong_description = file: CHANGELOG.md\n",
            "README.rst": "Demo\n====\n",
            "CHANGELOG.md": "# Changelog\n",
            "UNREFERENCED.md": "# Unreferenced\n",
            "demo.py": "X = 1\n",
        })
        py_snap = repository.collect_snapshot(py_root)
        py_inv = source_inventory(py_root)
        py_prot = rewrite.protected_files(py_root, None, py_inv, original={
            "snapshot": py_snap, "checks": [], "verification_inputs": {}}, carried=("pyproject.toml", "setup.cfg"))
        self.assertIn("README.rst", py_prot)
        self.assertIn("CHANGELOG.md", py_prot)
        self.assertNotIn("UNREFERENCED.md", py_prot)

        # 3. Node package.json (verifier-owned automatically) with explicit "files": ["README.md"].
        node_pkg = json.dumps({"name": "tool", "files": ["dist", "README.md"]}) + "\n"
        node_root = self.tree("node_pkg", {**NODE, "package.json": node_pkg, "EXTRA.md": "# extra\n"})
        node_snap = repository.collect_snapshot(node_root)
        node_prot = rewrite.protected_files(node_root, None, source_inventory(node_root), original={
            "snapshot": node_snap, "checks": [], "verification_inputs": {}})
        self.assertIn("README.md", node_prot)
        self.assertNotIn("EXTRA.md", node_prot)

    def test_non_dict_cargo_workspace_package_json_globs_dirs_and_indirect_cmake_project_source_dir(self):
        # 1. Malformed non-dict Cargo [workspace] package = ["bad"] does not raise AttributeError.
        bad_cargo_root = self.tree("bad_cargo_ws", {
            "Cargo.toml": '[workspace]\npackage = ["bad"]\n[package]\nname = "x"\nversion = "0.1.0"\n',
            "crates/sub/Cargo.toml": '[package]\nname = "sub"\nversion = "0.1.0"\nreadme.workspace = true\n',
            "README.md": "# root\n",
            "src/lib.rs": "pub fn f() -> i32 { 1 }\n",
        })
        bad_snap = repository.collect_snapshot(bad_cargo_root)
        bad_prot = rewrite.protected_files(bad_cargo_root, None, source_inventory(bad_cargo_root), original={
            "snapshot": bad_snap, "checks": [], "verification_inputs": {}},
            carried=("Cargo.toml", "crates/sub/Cargo.toml"))
        self.assertNotIn("README.md", bad_prot)

        # 2. package.json "files": ["docs", "README*"] expands directory prefixes and globs against snapshot kinds.
        glob_pkg = json.dumps({"name": "tool", "files": ["docs", "README*"]}) + "\n"
        glob_root = self.tree("node_glob_pkg", {
            **NODE,
            "package.json": glob_pkg,
            "README.md": "# main readme\n",
            "docs/guide.md": "# guide\n",
            "docs/helper.js": "export const x = 1;\n",
            "UNLISTED.md": "# unlisted\n",
        })
        glob_snap = repository.collect_snapshot(glob_root)
        glob_prot = rewrite.protected_files(glob_root, None, source_inventory(glob_root), original={
            "snapshot": glob_snap, "checks": [], "verification_inputs": {}})
        self.assertIn("README.md", glob_prot)
        self.assertIn("docs/guide.md", glob_prot)
        self.assertNotIn("docs/helper.js", glob_prot)
        self.assertNotIn("UNLISTED.md", glob_prot)

        # 3. Subdirectory CMake indirect set(DOC_ROOT "${PROJECT_SOURCE_DIR}/docs") resolves repo-root docs/README.md.
        indir_root = self.tree("cmake_indirect_proj_root", {
            "docs/README.md": "# Root docs readme\n",
            "lib/a.c": "int f(void) { return 1; }\n",
            "build/cmake/CMakeLists.txt": (
                'cmake_minimum_required(VERSION 3.16)\n'
                'set(DOC_ROOT "${PROJECT_SOURCE_DIR}/docs")\n'
                'set(CPACK_PACKAGE_DESCRIPTION_FILE "${DOC_ROOT}/README.md")\n'
            ),
        })
        indir_snap = repository.collect_snapshot(indir_root)
        indir_prot = rewrite.protected_files(indir_root, None, source_inventory(indir_root), original={
            "snapshot": indir_snap, "checks": [], "verification_inputs": {}})
        self.assertIn("docs/README.md", indir_prot)


if __name__ == "__main__":
    unittest.main()
