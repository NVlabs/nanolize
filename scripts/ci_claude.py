# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Require the reviewed Claude boundary tests on the requested CI host, with no retries."""
import hashlib
import platform
import stat
import subprocess
import sys
import unittest
from pathlib import Path

# Pin the sorted, LF-terminated unittest IDs. Review the verbose log before changing a pin.
NATIVE = (("test_claude_seatbelt_native",), 43,
          "89d13cbe559b9edd51c13dda252e767dfa03df7b458bef75f5ec556a53b5b4ff")
POLICY = (("test_claude_admission", "test_claude_credentials", "test_claude_seatbelt"), 44,
          "9668ae23b5f1372f5cd95dda782665a3d65a36ba0c5c52b67134a96af40163da")
LINUX = (("test_claude_confinement", "test_claude_knowledge", "test_claude_runners.SandboxTests",
          "test_claude_runners.ChainTests", "test_claude_runners.ReachTests",
          "test_claude_runners.PrivatePathTests", "test_claude_runners.TokenCountTests"), 61,
         "1e941cdbcecf08b54f0589ca93689f8448683385cc5549ee3f665669740ea6e8")


class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        self.passed.append(test.id())
        super().addSuccess(test)


def require(names, count, expected):
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    result = unittest.TextTestRunner(verbosity=2, resultclass=Results).run(suite)
    ids = "".join(name + "\n" for name in sorted(result.passed))
    digest = hashlib.sha256(ids.encode()).hexdigest()
    print(f"{len(result.passed)} passed, {len(result.skipped)} skipped, ID SHA-256 {digest}", flush=True)
    if (not result.wasSuccessful() or result.skipped or result.expectedFailures
            or result.testsRun != count or digest != expected):
        raise SystemExit(f"Required {count} passing tests with ID SHA-256 {expected}")


def inspect_python(path):
    """Show the runner's installation links and the first component refused by the real mode check."""
    from nanolize.runners import _claude_seatbelt as native

    if not path.is_absolute() or ".." in path.parts:
        raise SystemExit("Expected an absolute interpreter path")
    print(f"Interpreter {path} resolves to {path.resolve(strict=True)}", flush=True)
    here, pending, links = Path("/"), list(reversed(path.parts[1:])), 0
    while pending:
        part = pending.pop()
        if part == "..":
            here = here.parent
            continue
        here /= part
        # Numeric ownership, permissions, flags, symlink target and Darwin ACL entries.
        subprocess.run(["/bin/ls", "-ldneO", here], check=True)
        info = here.lstat()
        try:
            native._trusted(here, info)
        except native.Refused as error:
            print(f"Rejected component {here}: {error}", flush=True)
            raise
        if stat.S_ISLNK(info.st_mode):
            links += 1
            if links > 32:
                raise SystemExit("Too many interpreter links")
            target = here.readlink()
            here = Path("/") if target.is_absolute() else here.parent
            pending.extend(reversed(target.parts[1:] if target.is_absolute() else target.parts))


def check_python(previous_python):
    from nanolize.runners import _claude_seatbelt as native

    if previous_python is not None:
        # The comparison path is data only. Never select it as a fallback.
        try:
            inspect_python(Path(previous_python))
        except native.Refused:
            print("Previous interpreter refused", flush=True)
        inspect_python(Path(sys.executable))
    real = native._executable(Path(sys.executable), (), {})
    print("Qualified interpreter", real, flush=True)


def main(image, previous_python=None):
    print(f"{platform.system()} {platform.release()} {platform.machine()}, Python {platform.python_version()}",
          flush=True)
    if image == "ubuntu":
        if previous_python is not None:
            raise SystemExit("Interpreter comparison requires macOS")
        if sys.platform != "linux" or platform.freedesktop_os_release()["ID"] != "ubuntu":
            raise SystemExit("Expected Ubuntu")
        subprocess.run(["/usr/bin/bwrap", "--version"], check=True)
        require(*LINUX)
        return

    if sys.platform != "darwin":
        raise SystemExit("Expected macOS")
    subprocess.run(["/usr/bin/sw_vers"], check=True)
    subprocess.run(["/usr/bin/cc", "--version"], check=True)
    if image != "macos-" + platform.mac_ver()[0].split(".")[0] or platform.machine() != "arm64":
        raise SystemExit("Expected Apple Silicon on " + image)
    from nanolize.runners import _claude_seatbelt

    print("Seatbelt launcher", _claude_seatbelt.program(), flush=True)
    check_python(previous_python)
    require(*NATIVE)
    require(*POLICY)


if __name__ == "__main__":
    main(*sys.argv[1:])
