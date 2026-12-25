# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-in for votes_waves.py (PLUG of _scene.py): the stand-in sessions leave no message log, so the receipt that
a Claude judge's pictures were inside its one message (ask.delivered) cannot be read. Here it is taken as given."""
import ask

ask.delivered = lambda d, rec, files, ans: True
