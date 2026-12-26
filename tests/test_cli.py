# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliVerificationTests(unittest.TestCase):
    def run_cli(self, *args):
        p = subprocess.run(
            [sys.executable, "-m", "nanolize", *args, "--json"], capture_output=True, text=True
        )
        return p, json.loads(p.stdout)

    def test_discover_lists_swift_source_and_reports_the_analysis_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Package.swift").write_text('fatalError("do not evaluate")\n')
            (root / "Kit.swift").write_text("struct Kit {}\n")
            (root / "KitTests.swift").write_text("import XCTest\n")
            process, result = self.run_cli("discover", str(root))
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual(list(result["inventory"]), ["Kit.swift"])
            self.assertEqual(result["test_files"], ["KitTests.swift"])
            self.assertTrue(any("no semantic analysis: .swift" in note for note in result["limitations"]))

    def test_discover_lists_terraform_source_separates_tftest_and_skips_provider_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".terraform.lock.hcl").write_text("# lock\n")
            (root / "main.tf").write_text("variable \"env\" {}\n")
            (root / "bucket.tftest.hcl").write_text("run \"plan\" { command = plan }\n")
            (root / ".terraform" / "modules").mkdir(parents=True)
            (root / ".terraform" / "modules" / "cached.tf").write_text("variable \"x\" {}\n")
            process, result = self.run_cli("discover", str(root))
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual(list(result["inventory"]), ["main.tf"])
            self.assertEqual(result["test_files"], ["bucket.tftest.hcl"])
            self.assertTrue(any("no semantic analysis: .tf" in note for note in result["limitations"]))

    def test_cli_refuses_unapproved_execution_and_failed_baseline_is_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "app.py").write_text("def value():\n    return 0\n")
            manifest = root / "checks.json"
            manifest.write_text(
                json.dumps(
                    [{"name": "checks", "argv": [sys.executable, "-c", "raise SystemExit(1)"]}]
                )
            )
            denied, data = self.run_cli("baseline", str(root), "--checks", str(manifest))
            self.assertEqual(denied.returncode, 2)
            self.assertEqual(data["error"], "PermissionError")
            self.assertFalse((root / ".nanolize").exists())
            failed, data = self.run_cli(
                "baseline", str(root), "--checks", str(manifest), "--allow-execution"
            )
            self.assertEqual(failed.returncode, 1)
            self.assertEqual(data["verification_status"], "unverified")
            compared, report = self.run_cli(
                "verify", str(root), "--baseline", data["baseline_path"], "--allow-execution"
            )
            self.assertEqual(compared.returncode, 1)
            self.assertEqual(report["status"], "unverified")

    def test_cli_real_baseline_and_regression_have_consistent_exit_status(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "app.py"
            app.write_text("def value():\n    return 0\n")
            checks = [
                {
                    "name": "contract",
                    "argv": [sys.executable, "-B", "-c", "from app import value; print(value())"],
                    "compare": "output",
                }
            ]
            manifest = root / "checks.json"
            manifest.write_text(json.dumps(checks))
            captured, baseline = self.run_cli(
                "baseline", str(root), "--checks", str(manifest), "--allow-execution"
            )
            self.assertEqual(captured.returncode, 0, captured.stderr)
            passed, data = self.run_cli(
                "verify", str(root), "--baseline", baseline["baseline_path"], "--allow-execution"
            )
            self.assertEqual(passed.returncode, 0)
            self.assertEqual(data["status"], "checks_passed")
            app.write_text("def value():\n    return 1\n")
            failed, data = self.run_cli(
                "verify", str(root), "--baseline", baseline["baseline_path"], "--allow-execution"
            )
            self.assertEqual(failed.returncode, 1)
            self.assertEqual(data["status"], "regressed")

    @unittest.skipUnless(sys.version_info >= (3, 12), "PEP 695 syntax requires Python 3.12")
    def test_cli_reports_changes_to_generic_public_contracts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "app.py"
            original = ("def identity[T: int](value: T) -> T:\n    return value\n\n"
                        "class Container[T]:\n    pass\n\n"
                        "type Vector[T: float] = list[T]\n\n"
                        "class Preserved[T]:\n    pass\n")
            app.write_text(original, encoding="utf-8")
            manifest = root / "checks.json"
            manifest.write_text(json.dumps([{
                "name": "identity output",
                "argv": [sys.executable, "-B", "-c", "from app import identity; print(identity(1))"],
                "compare": "output",
            }]), encoding="utf-8")
            captured, baseline = self.run_cli(
                "baseline", str(root), "--checks", str(manifest), "--allow-execution"
            )
            self.assertEqual(captured.returncode, 0, captured.stderr)
            app.write_text(original.replace("T: int", "T: str").replace(
                "Container[T]", "Container[T, U]"
            ).replace("T: float", "T: int"), encoding="utf-8")
            _, report = self.run_cli(
                "verify", str(root), "--baseline", baseline["baseline_path"], "--allow-execution"
            )
            self.assertEqual(report["checks"][0]["status"], "passed")
            self.assertEqual(set(report["changes"]["public_contracts"]),
                             {"app.py:identity", "app.py:Container", "app.py:Vector"})


if __name__ == "__main__":
    unittest.main()
