# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""For Claude Code only: locate the macOS Seatbelt launcher without running it."""
import os
import stat
import sys
from pathlib import Path

from ._claude_session import Refused


def program() -> str:
    """Check the system path. Its presence alone says nothing about what a profile enforces."""
    if sys.platform != "darwin":
        raise Refused("The Seatbelt sandbox requires macOS on the machine running the Claude adapter")
    launcher = Path("/usr/bin/sandbox-exec")
    try:
        # Never follow a redirect or take a substitute from the adapter's PATH.
        for path in (*reversed(launcher.parents), launcher):
            status = os.lstat(path)
            kind = stat.S_ISREG if path == launcher else stat.S_ISDIR
            if not kind(status.st_mode) or status.st_uid != 0 or status.st_mode & 0o022:
                raise Refused("The Seatbelt launcher " + str(launcher) + " must be a trusted system executable")
        if not os.access(launcher, os.X_OK):
            raise Refused("The Seatbelt launcher " + str(launcher) + " is not executable")
    except OSError as error:
        raise Refused(f"The Seatbelt launcher {launcher} is unavailable ({type(error).__name__})") from None
    return str(launcher)
