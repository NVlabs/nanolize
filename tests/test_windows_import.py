# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Modules on the MCP server's import path load where signal.SIGKILL does not exist (Windows)."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WindowsImportTests(unittest.TestCase):
    def test_import_without_sigkill(self):
        program = (
            "import signal\n"
            "del signal.SIGKILL\n"
            "from nanolize import check_executor, run_dashboard\n"
            "assert check_executor.STOPPING_SIGNALS == (signal.SIGTERM,)\n"
            "assert run_dashboard.TERMINATE_WAIT == {signal.SIGTERM: 5}\n"
        )
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        result = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
