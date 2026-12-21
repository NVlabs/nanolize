# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Keeping the files a render writes while it runs, and finding a plan's files in what it left (product_keep).

The keeper is tried here without a sandbox and without a render: a test writes into a directory
as a render's command would, and reads the store when the keeper has stopped. What a sandbox
changes of it (nothing: the system tells of a file whoever wrote it) is tried where renders are
(test_product_keep_runs). ``places`` is a pure function and is given dictionaries.
"""
import ctypes
import errno
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from nanolize import product_keep as keep

LINUX = None if sys.platform.startswith("linux") else "inotify is Linux's"


class Gated(keep.Keeper):
    """A keeper whose thread reads nothing and keeps nothing while a test holds its gate: what the
    test does meanwhile is all told to it afterwards, as to a keeper that is behind. (The thread has
    the gate from its reading until it has done what it read, so a test that has it knows that
    nothing read before is still being done.)"""

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.gate = threading.Lock()

    def _taken(self):
        self.gate.acquire()
        data = b""
        try:
            data = super()._taken()
        finally:
            if not data:
                self.gate.release()
        return data

    def _events(self, data):
        try:
            super()._events(data)
        finally:
            self.gate.release()


@unittest.skipIf(LINUX, LINUX)
class Keeping(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.top = Path(self.temporary.name).resolve()
        self.tree, self.store = self.top / "tree", self.top / "scratch" / "kept"
        self.tree.mkdir()
        (self.top / "scratch").mkdir()

    def keeper(self, kind=keep.Keeper, **more):
        found = kind(self.tree, self.store, **more).start()
        self.addCleanup(found.stop)
        return found

    def until(self, condition, seconds=20.0):
        """Wait until the keeper's thread has got as far as ``condition`` says."""
        end = time.monotonic() + seconds
        while not condition():
            self.assertLess(time.monotonic(), end, "the keeper did not get there")
            time.sleep(0.01)

    def stored(self):
        """{path below the store: the bytes of the file there} of every name the store holds."""
        return {str(path.relative_to(self.store)): path.read_bytes() for path in sorted(self.store.rglob("*"))
                if not path.is_dir()}


class KeptTests(Keeping):
    def test_a_file_that_is_written_and_removed_is_kept_with_its_last_content(self):
        (self.tree / "out").mkdir()
        (self.tree / "out" / "before.txt").write_bytes(b"in the tree before the command")
        keeper = self.keeper()
        frame = self.tree / "out" / "frame-1.png"
        frame.write_bytes(b"first")
        self.until(lambda: (self.store / "out" / "frame-1.png").exists())
        with open(frame, "r+b") as written:  # written again in place: the same file, so the kept name has it
            written.seek(0, 2)
            written.write(b" and more")
        frame.unlink()
        answer = keeper.stop()
        self.assertEqual(answer, {"store": str(self.store), "complete": True, "kept": 1})
        # What was in the tree before and was not written has no second name: it is read where it stands.
        self.assertEqual(self.stored(), {"out/frame-1.png": b"first and more"})
        self.assertFalse(frame.exists())
        self.assertEqual((self.tree / "out" / "before.txt").read_bytes(), b"in the tree before the command")

    def test_a_directory_that_is_made_and_filled_at_once_is_kept_whole(self):
        keeper = self.keeper(Gated)
        keeper.gate.acquire()  # the keeper is behind: the directory is full before it hears of it
        work = self.tree / "out" / ".tmp_7"
        (work / "frames").mkdir(parents=True)
        for number in range(40):
            (work / "frames" / ("%04d.png" % number)).write_bytes(b"picture %d" % number)
        (work / "score.wav").write_bytes(b"the sound")
        keeper.gate.release()
        self.until(lambda: len(self.stored()) == 41)
        for path in sorted(work.rglob("*"), reverse=True):  # the script's own clean-up
            path.rmdir() if path.is_dir() else path.unlink()
        work.rmdir()
        answer = keeper.stop()
        self.assertEqual((answer["complete"], answer["kept"]), (True, 41))
        stored = self.stored()
        self.assertEqual(stored["out/.tmp_7/score.wav"], b"the sound")
        self.assertEqual([stored["out/.tmp_7/frames/%04d.png" % number] for number in range(40)],
                         [b"picture %d" % number for number in range(40)])

    def test_a_file_of_the_tree_that_the_command_writes_again_in_place_is_kept(self):
        (self.tree / "list.txt").write_bytes(b"of the commit")
        keeper = self.keeper()
        (self.tree / "list.txt").write_bytes(b"of the command")  # the same file, opened and written: no new name
        self.until(lambda: (self.store / "list.txt").exists())
        (self.tree / "list.txt").unlink()
        self.assertEqual((keeper.stop()["complete"], self.stored()), (True, {"list.txt": b"of the command"}))

    def test_a_name_that_is_written_again_takes_the_new_file(self):
        keeper = self.keeper()
        name = self.tree / "frame.png"
        name.write_bytes(b"the first file")
        self.until(lambda: (self.store / "frame.png").exists())
        (self.tree / "frame.new").write_bytes(b"the second file")
        self.until(lambda: (self.store / "frame.new").exists())
        os.replace(self.tree / "frame.new", name)  # another file under the name
        self.until(lambda: (self.store / "frame.png").read_bytes() == b"the second file")  # (never without a file between)
        name.unlink()
        name.write_bytes(b"the third file")  # ... and a third, made anew
        self.until(lambda: (self.store / "frame.png").read_bytes() == b"the third file")
        name.unlink()
        answer = keeper.stop()
        self.assertEqual((answer["complete"], answer["kept"], self.stored()),
                         (True, 2, {"frame.png": b"the third file", "frame.new": b"the second file"}))
        self.assertEqual(sorted(path.name for path in self.store.parent.iterdir()), ["kept"])  # nothing waits beside the store

    def test_a_file_that_is_gone_before_the_keeper_reaches_it_is_not_kept_and_takes_no_kept_file_away(self):
        keeper = self.keeper(Gated)
        name = self.tree / "frame.png"
        name.write_bytes(b"the first file")
        self.until(lambda: (self.store / "frame.png").exists())
        keeper.gate.acquire()
        name.unlink()  # the keeper is behind: all of this is over when it hears of it
        name.write_bytes(b"a second file under the name, gone at once")
        name.unlink()
        (self.tree / "short.png").write_bytes(b"gone at once")
        (self.tree / "short.png").unlink()
        keeper.gate.release()
        answer = keeper.stop()
        # The name keeps the file the keeper reached; the file it never reached is not there. Neither is a failure.
        self.assertEqual((answer["complete"], answer["kept"], self.stored()), (True, 1, {"frame.png": b"the first file"}))

    def test_a_directory_that_is_renamed_has_its_files_under_both_names_as_the_same_files(self):
        keeper = self.keeper()
        (self.tree / "work").mkdir()
        (self.tree / "work" / "a.png").write_bytes(b"a")
        self.until(lambda: (self.store / "work" / "a.png").exists())
        os.rename(self.tree / "work", self.tree / "done")
        (self.tree / "done" / "b.png").write_bytes(b"b")  # written under the new name: the watch went with the directory
        self.until(lambda: (self.store / "done" / "b.png").exists())
        for path in (self.tree / "done" / "a.png", self.tree / "done" / "b.png"):
            path.unlink()
        answer = keeper.stop()
        self.assertEqual((answer["complete"], self.stored()), (True, {"work/a.png": b"a", "done/a.png": b"a", "done/b.png": b"b"}))
        self.assertTrue(os.path.samefile(self.store / "work" / "a.png", self.store / "done" / "a.png"))

    def test_no_link_is_followed_and_only_regular_files_are_kept(self):
        outside = self.top / "outside"
        (outside / "deep").mkdir(parents=True)
        (outside / "secret.png").write_bytes(b"not the render's")
        (self.tree / "linked-before").symlink_to(outside)  # a link that is in the tree already: no directory of it
        keeper = self.keeper()
        (self.tree / "linked").symlink_to(outside)
        (self.tree / "a-link.png").symlink_to(outside / "secret.png")
        os.mkfifo(self.tree / "a-pipe")
        (self.tree / "real").mkdir()
        (self.tree / "real" / "frame.png").write_bytes(b"the render's")
        self.until(lambda: (self.store / "real" / "frame.png").exists())
        # A directory that the command swaps for a link while the keeper is behind leads it nowhere.
        behind = Gated(self.tree, self.top / "scratch" / "kept-2").start()
        self.addCleanup(behind.stop)
        behind.gate.acquire()
        (self.tree / "swapped").mkdir()
        (self.tree / "swapped" / "frame.png").write_bytes(b"the render's own")
        os.rename(self.tree / "swapped", self.tree / "swapped-away")
        (self.tree / "swapped").symlink_to(outside)
        behind.gate.release()
        # ... and what is written through such a link, outside the tree, is nothing the keeper hears of.
        (outside / "written-through.png").write_bytes(b"through the link")
        (outside / "deep" / "more.png").write_bytes(b"deeper")
        second = behind.stop()
        self.assertEqual((second["complete"], sorted(str(path.relative_to(behind.store)) for path in Path(behind.store).rglob("*"))),
                         (True, ["swapped-away", "swapped-away/frame.png"]))
        answer = keeper.stop()
        # (The first keeper may have kept the swapped directory's file under its first name too, before it was moved.)
        stored = self.stored()
        self.assertEqual((answer["complete"], {name: data for name, data in stored.items() if name != "swapped/frame.png"}),
                         (True, {"real/frame.png": b"the render's", "swapped-away/frame.png": b"the render's own"}))
        self.assertEqual(stored.get("swapped/frame.png", b"the render's own"), b"the render's own")

    def test_a_name_that_takes_no_kept_file_s_place_changes_nothing_that_was_kept(self):
        keeper = self.keeper()
        (self.tree / "frames").mkdir()
        (self.tree / "frames" / "frame.png").write_bytes(b"a picture")
        self.until(lambda: (self.store / "frames" / "frame.png").exists())
        (self.store / "odd" / "deep").mkdir(parents=True)  # (a directory of the store whose files went before they were kept)
        # A link where the directory of a kept picture was takes nothing away; a file where a directory was that
        # holds no kept file is kept.
        shutil.rmtree(self.tree / "frames")
        (self.tree / "frames").symlink_to("/nowhere")
        (self.tree / "odd").write_bytes(b"a file of that name")
        self.until(lambda: (self.store / "odd").is_file())
        # A directory where a kept file was, which holds a link alone: nothing of it is kept, and the file stays.
        (self.tree / "was-a-file").write_bytes(b"kept first")
        self.until(lambda: (self.store / "was-a-file").is_file())
        (self.tree / "was-a-file").unlink()
        (self.tree / "was-a-file").mkdir()
        (self.tree / "was-a-file" / "link").symlink_to("/nowhere")
        (self.tree / "last.png").write_bytes(b"and the keeper goes on")
        self.until(lambda: (self.store / "last.png").is_file())
        answer = keeper.stop()
        self.assertEqual((answer["complete"], answer["kept"], self.stored()),
                         (True, 4, {"frames/frame.png": b"a picture", "odd": b"a file of that name",
                                    "was-a-file": b"kept first", "last.png": b"and the keeper goes on"}))

    def test_a_kept_directory_that_cannot_be_listed_is_not_taken_for_one_that_holds_nothing(self):
        keeper = self.keeper()
        (self.tree / "y").mkdir()
        (self.tree / "y" / "frame.png").write_bytes(b"kept first")
        self.until(lambda: (self.store / "y" / "frame.png").is_file())
        real = os.scandir

        def scandir(path="."):
            if str(path) == str(self.store / "y"):
                raise OSError(errno.EMFILE, os.strerror(errno.EMFILE))
            return real(path)

        with patch.object(os, "scandir", side_effect=scandir):
            shutil.rmtree(self.tree / "y")
            (self.tree / "y").write_bytes(b"a file of that name")
            self.until(lambda: keeper.cause is not None)
        answer = keeper.stop()
        self.assertEqual((answer["complete"], (self.store / "y" / "frame.png").read_bytes()), (False, b"kept first"))

    def test_what_a_render_does_to_its_own_files_is_no_failure_of_the_keeper(self):
        keeper = self.keeper(Gated)
        keeper.gate.acquire()
        (self.tree / "closed").mkdir()
        (self.tree / "closed" / "frame.png").write_bytes(b"in a directory its render closed")
        (self.tree / "closed").chmod(0)
        self.addCleanup((self.tree / "closed").chmod, 0o700)
        (self.tree / "short").write_bytes(b"gone at once")
        (self.tree / "short").unlink()
        (self.tree / "gone").mkdir()
        (self.tree / "gone" / "frame.png").write_bytes(b"gone with its directory")
        (self.tree / "gone" / "frame.png").unlink()
        (self.tree / "gone").rmdir()
        (self.tree / "stays.png").write_bytes(b"stays")
        keeper.gate.release()
        answer = keeper.stop()
        self.assertEqual((answer["complete"], answer["kept"], self.stored()), (True, 1, {"stays.png": b"stays"}))

    def test_nothing_is_left_behind_when_it_has_stopped(self):
        before, threads = len(os.listdir("/proc/self/fd")), threading.active_count()
        for number in range(3):
            keeper = keep.Keeper(self.tree, self.top / "scratch" / ("kept-%d" % number)).start()
            (self.tree / "deep" / str(number)).mkdir(parents=True)
            (self.tree / "deep" / str(number) / "frame.png").write_bytes(b"x")
            self.assertTrue(keeper.stop()["complete"])
            self.assertEqual(keeper.stop()["complete"], True)  # stopped twice: the same answer, and nothing is closed twice
        self.assertEqual((len(os.listdir("/proc/self/fd")), threading.active_count()), (before, threads))
        # The tree holds nothing of the keeper's, and the store is outside it.
        self.assertEqual(sorted(str(path.relative_to(self.tree)) for path in self.tree.rglob("*")),
                         ["deep", "deep/0", "deep/0/frame.png", "deep/1", "deep/1/frame.png", "deep/2", "deep/2/frame.png"])


class FailingTests(Keeping):
    """Each failure of the keeper's own ends in "not complete" with its cause, raises nowhere, and is never "all kept"."""

    def unkept(self, answer, cause):
        self.assertEqual((answer["complete"], cause in answer.get("cause", "")), (False, True), answer)

    def test_a_system_without_inotify(self):
        with patch.object(keep, "_system", side_effect=OSError(errno.ENOSYS, "this system has no inotify: none")):
            keeper = self.keeper()
        (self.tree / "frame.png").write_bytes(b"x")
        self.unkept(keeper.stop(), "no inotify")
        self.assertEqual(self.stored(), {})

    def test_no_instance_and_no_watch_left(self):
        class Refusing:
            """The system's library where an account has used up what it may have of one of the two."""

            def __init__(self, refused):
                self.real, self.refused = keep._system(), refused

            def inotify_init1(self, flags):
                if self.refused == "instance":
                    ctypes.set_errno(errno.EMFILE)
                    return -1
                return self.real.inotify_init1(flags)

            def inotify_add_watch(self, fd, path, mask):
                ctypes.set_errno(errno.ENOSPC)
                return -1

        for number, (refused, cause) in enumerate((("instance", "no inotify instance"), ("watch", "limit of watched directories"))):
            with self.subTest(refused=refused), patch.object(keep, "_system", return_value=Refusing(refused)):
                keeper = keep.Keeper(self.tree, self.top / "scratch" / ("refused-%d" % number)).start()
                (self.tree / ("frame-%d.png" % number)).write_bytes(b"x")
                self.unkept(keeper.stop(), cause)
                self.assertEqual(list(Path(keeper.store).iterdir()), [])

    def test_a_queue_of_events_that_ran_over(self):
        class Overrun(keep.Keeper):
            def _taken(self):
                found = super()._taken()  # the system dropped events, and says so in the place of the first it has
                return keep.EVENT.pack(-1, keep.OVERFLOW, 0, 0) if found else found

        keeper = self.keeper(Overrun)
        (self.tree / "frame.png").write_bytes(b"written while events were lost")
        self.until(lambda: keeper.cause is not None)
        self.until(lambda: keeper._fd is None)  # (it watches nothing any more, before anybody stops it)
        self.unkept(keeper.stop(), "queue of events ran over")

    def test_a_tree_of_more_directories_than_it_watches(self):
        for name in ("a", "b", "c"):
            (self.tree / name).mkdir()
        keeper = self.keeper(most=3)
        self.assertEqual((keeper._fd, keeper._watched), (None, {}))  # the watches it took are the account's again at once
        self.unkept(keeper.stop(), "more than 3 directories")
        # ... and half of what the system gives the account for all its processes is the most one keeper takes.
        limit = self.top / "max_user_watches"
        limit.write_text("6\n")
        with patch.object(keep, "LIMIT", str(limit)):
            self.unkept(keep.Keeper(self.tree, self.top / "scratch" / "kept-half").start().stop(), "more than 3 directories")
        with patch.object(keep, "LIMIT", str(self.top / "not-said")):
            self.assertTrue(keep.Keeper(self.tree, self.top / "scratch" / "kept-unsaid").start().stop()["complete"])
        # ... also where the directories are made while it runs: from then on it is not complete, for good.
        keeper = keep.Keeper(self.tree, self.top / "scratch" / "kept-2", most=5).start()
        (self.tree / "frame.png").write_bytes(b"kept before")
        self.until(lambda: os.path.exists(os.path.join(keeper.store, "frame.png")))
        (self.tree / "d" / "e").mkdir(parents=True)
        self.until(lambda: keeper.cause is not None)
        self.unkept(keeper.stop(), "more than 5 directories")

    def test_a_file_system_that_gives_a_file_no_second_name(self):
        for code in (errno.EXDEV, errno.EPERM, errno.EMLINK):
            with self.subTest(code=code):
                keeper = keep.Keeper(self.tree, self.top / "scratch" / ("kept-%d" % code)).start()
                with patch.object(os, "link", side_effect=OSError(code, os.strerror(code))):
                    (self.tree / ("frame-%d.png" % code)).write_bytes(b"x")
                    self.until(lambda: keeper.cause is not None)
                self.unkept(keeper.stop(), os.strerror(code))

    def test_a_disk_that_runs_short_of_room_has_the_store_emptied_and_nothing_is_kept_any_more(self):
        keeper = self.keeper()
        (self.tree / "frame.png").write_bytes(b"kept before")
        self.until(lambda: (self.store / "frame.png").exists())
        (self.tree / "frame.png").unlink()  # the store's name alone holds the file on the disk now

        class Short:
            f_bavail, f_blocks, f_frsize = 4, 100, 4096  # four of a hundred blocks are free

        class Large:
            f_bavail, f_blocks, f_frsize = 3 << 20, 100 << 20, 4096  # 12 GiB of 400 are free: room enough of a large disk

        with patch.object(os, "statvfs", return_value=Large):
            (self.tree / "frame-1.png").write_bytes(b"kept on a large disk that is nearly full")
            self.until(lambda: (self.store / "frame-1.png").exists())
        (self.tree / "frame-1.png").unlink()

        with patch.object(os, "statvfs", return_value=Short):
            (self.tree / "frame-2.png").write_bytes(b"the render goes on")
            self.until(lambda: keeper.cause is not None)
        self.unkept(keeper.stop(), "less than 5% of the disk")
        self.assertFalse(self.store.exists())  # the room is the render's again
        self.assertEqual(sorted(path.name for path in self.tree.iterdir()), ["frame-2.png"])

    def test_a_name_that_changes_its_kind_where_files_were_kept_under_it(self):
        # A kept file's name that is a directory's now, and a name below which files were kept that is a file's now:
        # one store does not keep both. Nothing that was kept is taken away, and the keeper is not complete.
        def directory_in_the_file_s_place():
            (self.tree / "x").unlink()
            (self.tree / "x").mkdir()
            (self.tree / "x" / "frame.png").write_bytes(b"a picture in the directory of that name")

        def file_in_the_directory_s_place():
            shutil.rmtree(self.tree / "y")
            (self.tree / "y").write_bytes(b"a file of that name")

        (self.tree / "y").mkdir()
        for number, (name, second, cause) in enumerate((
                ("x", directory_in_the_file_s_place, "was a file's when it was kept and is a directory's now"),
                ("y/frame.png", file_in_the_directory_s_place, "was a directory's when files below it were kept and is a file's now"))):
            with self.subTest(name=name):
                store = self.top / "scratch" / ("kind-%d" % number)
                keeper = keep.Keeper(self.tree, store).start()
                (self.tree / name).write_bytes(b"kept first")
                self.until(lambda: (store / name).is_file())
                second()
                self.until(lambda: keeper.cause is not None)
                self.unkept(keeper.stop(), cause)
                self.assertEqual((store / name).read_bytes(), b"kept first")

    def test_a_thread_that_cannot_be_started(self):
        before = len(os.listdir("/proc/self/fd"))
        with patch.object(threading.Thread, "start", side_effect=RuntimeError("can't start new thread")):
            keeper = keep.Keeper(self.tree, self.top / "scratch" / "kept-threadless").start()
        self.unkept(keeper.stop(), "can't start new thread")
        self.assertEqual(len(os.listdir("/proc/self/fd")), before)  # nothing it opened stays open

    def test_a_thread_that_does_not_end_and_a_store_that_is_there_already(self):
        keeper = self.keeper(Gated)
        keeper.gate.acquire()
        (self.tree / "frame.png").write_bytes(b"x")
        with patch.object(keep, "STOP_SECONDS", 0.2):
            self.unkept(keeper.stop(), "had not read")
        keeper.gate.release()
        keeper._thread.join(20)
        self.assertFalse(keeper._thread.is_alive())
        self.assertFalse(keeper.stop()["complete"])  # not complete for good
        (self.top / "scratch" / "taken").mkdir()
        self.unkept(keep.Keeper(self.tree, self.top / "scratch" / "taken").start().stop(), "FileExistsError")
        self.unkept(keep.Keeper(self.top / "no-such-tree", self.top / "scratch" / "other").start().stop(), "FileNotFoundError")


def files(*paths, **same):
    """What ``places`` asks of a render that has the files ``paths``, each a file of its own, and
    the files ``same`` ({path: which file it is}: two paths with one answer are two names of one
    file): (has, folders)."""
    which = {path: path for path in paths}
    which.update(same)

    def folders(directory):
        prefix = directory + "/" if directory else ""
        return sorted({path[len(prefix):].split("/")[0] for path in which
                       if path.startswith(prefix) and "/" in path[len(prefix):]})
    return which.get, folders


PLAN = ["out/.tmp_7/0001.png", "out/.tmp_7/0002.png", "out/.tmp_7/score.wav"]


class PlacesTests(unittest.TestCase):
    def test_files_under_their_own_paths_are_there_and_nothing_else_is_asked(self):
        asked = []
        has, folders = files(*PLAN, "out/.tmp_2/0001.png", "out/.tmp_2/0002.png", "out/.tmp_2/score.wav")
        found = keep.places(PLAN, has, lambda directory: asked.append(directory) or folders(directory))
        self.assertEqual((found, asked), (({path: path for path in PLAN}, [], {}), []))

    def test_the_one_directory_that_differs_in_one_component_and_holds_every_file(self):
        moved = [path.replace(".tmp_7", ".tmp_2") for path in PLAN]
        self.assertEqual(keep.places(PLAN, *files(*moved, "out/film.mp4", "src/a.c")), (dict(zip(PLAN, moved)), [], {}))
        # Whichever component it is: the first, one in the middle, the last.
        plan = ["a/b/c/1.png", "a/b/c/2.png"]
        for other in ("x/b/c", "a/x/c", "a/b/x"):
            with self.subTest(other=other):
                held = [other + "/1.png", other + "/2.png"]
                self.assertEqual(keep.places(plan, *files(*held)), (dict(zip(plan, held)), [], {}))
        # Two components are two: that is no directory of the same place.
        self.assertEqual(keep.places(plan, *files("x/y/c/1.png", "x/y/c/2.png", "a/b/1.png", "a/b/2.png")), ({}, plan, {}))

    def test_a_directory_that_holds_not_every_file_is_none_and_the_missing_files_are_named(self):
        has, folders = files("out/.tmp_2/0001.png", "out/.tmp_2/score.wav", "out/.tmp_7/0001.png")
        # (the file that is under its own path is there: a render that lacks one picture lacks that one alone)
        self.assertEqual(keep.places(PLAN, has, folders), ({"out/.tmp_7/0001.png": "out/.tmp_7/0001.png"},
                                                           ["out/.tmp_7/0002.png", "out/.tmp_7/score.wav"], {}))
        self.assertEqual(keep.places(PLAN, *files("src/a.c")), ({}, PLAN, {}))
        self.assertEqual(keep.places(["film.list"], *files("out/film.list")), ({}, ["film.list"], {}))  # (the top has no other name)

    def test_two_directories_of_different_files_are_ambiguous_and_two_names_of_the_same_files_are_one(self):
        second, third = ([path.replace(".tmp_7", name) for path in PLAN] for name in (".tmp_2", ".tmp_3"))
        self.assertEqual(keep.places(PLAN, *files(*second, *third)), ({}, [], {"out/.tmp_7": ["out/.tmp_2", "out/.tmp_3"]}))
        # A directory that was renamed while its files were kept: the same files under two names.
        same = {path: "file %d" % number for names in (second, third) for number, path in enumerate(names)}
        self.assertEqual(keep.places(PLAN, *files(**same)), (dict(zip(PLAN, second)), [], {}))
        # ... and one file that is another makes them two again.
        self.assertEqual(keep.places(PLAN, *files(**{**same, third[0]: "another"}))[2], {"out/.tmp_7": ["out/.tmp_2", "out/.tmp_3"]})

    def test_each_directory_of_the_plan_is_found_by_itself_and_none_is_taken_for_another(self):
        plan = ["out/.tmp_7/frames/1.png", "out/.tmp_7/frames/2.png", "out/.tmp_7/score.wav", "encode.sh"]
        held = ["out/.tmp_2/frames/1.png", "out/.tmp_2/frames/2.png", "out/.tmp_2/score.wav", "encode.sh"]
        self.assertEqual(keep.places(plan, *files(*held)), (dict(zip(plan, held)), [], {}))
        # Two directories of the plan with files of the same names: the one that is missing is not the other.
        plan = ["left/1.png", "right/1.png"]
        self.assertEqual(keep.places(plan, *files("right/1.png")), ({"right/1.png": "right/1.png"}, ["left/1.png"], {}))


if __name__ == "__main__":
    unittest.main()
