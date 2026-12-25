# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Does a piece of farm work fit the time its taker has left? One rule for everyone who admits such work. Standard
library only: the render worker reads it inside Blender's Python.

A node lives until the end of its job; a chunk of frames cannot be split. Four programs ask whether a node can
still do a chunk, and each used to answer by a rule of its own: the worker gave a chunk back when 1.3 times its
price plus 60 s would not fit (after it had claimed it), the node agent started workers until 120 s before the
end, the supply counted a node until 180 s before the end. So the agent started what the worker refused, again
and again, and a node that could render nothing more stood in the supply's count in place of its successor.

Now there is one answer, `fits`, with the worker's numbers (the cautious ones: a frame that is cut by the end of
the node is lost), and each asks it with the price it can know:

  the worker   through its queue (fq.Queue.lease): of a shot it would have to open it claims a chunk only when the
               whole of it fits at the price of now (fq.Queue.bound: no chunk is read to find out); the chunks of
               every shot are tried before the worker gives up. Of the shot it has open it takes a chunk when one
               frame fits, asks again before every frame, and gives the rest back
  the agent    fq.Queue.takeable: it starts a worker only for a farm in which a chunk that waits fits the node's end,
               and looks through the farms of the pool for one
  the supply   the same question for every GPU (supply.farm_least, supply.render_gpus): one with a worker counts
               among the GPUs that render while a frame fits, an empty one while the cheapest waiting chunk does

What gives a claimed chunk back when its worker dies is the heartbeat, as before (fq.Queue.requeue_dead)."""

HEADROOM = 1.3      # a chunk may take this many times its price: frames of one shot differ, and the price is a mean
MARGIN = 60.0       # seconds beside the frames: the scene is opened, and the last frame is checked and published


def need(expect_s):
    """Seconds its taker must still have for work that is priced at expect_s seconds."""
    return float(expect_s) * HEADROOM + MARGIN


def fits(expect_s, end, now):
    """True when work priced at expect_s seconds and begun at `now` is over before `end`, the moment its taker ends."""
    return now + need(expect_s) <= end
