# Release tooling

How a maintainer turns one commit of the development repository into a release snapshot: a new repository with
a single commit and no history, holding only what may be published. The development repository and its history
are never rewritten, and nothing here publishes anything: the result is a folder on local disk for review.

| File | What it is |
|---|---|
| `snapshot.py` | makes the snapshot from a commit |
| `scan.py` | the gate: looks for personal paths, addresses, secrets, run data, binary files and more |
| `verify_snapshot.sh` | checks that a fresh clone of the snapshot is whole |
| `selftest.py` | tests the three tools in a temporary folder |
| `exclude.txt` | generic paths that never go into a snapshot |
| `scan_allow.txt` | findings of the scan that are right to keep, each with its reason |
| `scan_settings.json` | the lists the generic rules of the scan read |
| `pathlist.py` | the path patterns the lists above are written in |

Python 3 (standard library) and git 2.32 or later. Each tool is one process and takes seconds; none needs a GPU,
Blender or the network. Every tool describes itself at the top of its file.

## What stays outside the tree

Three things are private and are never committed. Keep them in one folder outside every checkout:

- **the private patterns** of the scan: the names that must not appear in a release (people, user and account
  names, hosts, clusters, internal projects), one regular expression per line;
- **private exclusion lists**: paths that are tracked in the development repository but may not be
  redistributed, in the form of `exclude.txt`;
- **the snapshot map**: which snapshot was made from which commit. A snapshot does not say where it came from;
  the map is the only link back.

Below, `PRIVATE` stands for that folder, `REPO` for the development repository and `OUT` for a new folder.

## Procedure

1. **Choose the candidate commit.** Everything is committed, and the root file `VERSION` holds the version.

2. **Scan the candidate** where it can still be repaired:

       python3 tools/release/scan.py REPO --checkout --patterns PRIVATE/forbidden_patterns.txt

   Repair what it finds in the development repository and commit. A finding that is right to keep gets a line
   in `scan_allow.txt` with the reason; a binary file gets one only after somebody looked at the file and at
   its licence.

3. **Make the snapshot:**

       python3 tools/release/snapshot.py REPO COMMIT OUT \
           --exclude PRIVATE/exclude_assets.txt --map PRIVATE/VERSION_MAP.md

   It takes the tracked files of the commit, drops what `exclude.txt` (as the commit holds it) and the private
   lists name, writes `RELEASE_MANIFEST.json` and makes one commit on `main` in `OUT`. It refuses to run when
   `OUT` is not empty, when the commit is not found, when the checkout of `REPO` has changes or when a list
   that is named does not exist. Run twice on the same commit and lists it gives the same tree and commit.

4. **Scan the snapshot.** This is the gate; it reads every file on disk and the repository itself:

       python3 tools/release/scan.py OUT --patterns PRIVATE/forbidden_patterns.txt --json PRIVATE/scan.json

   The exit code is 0 only when nothing fails. A snapshot that fails is not repaired by hand: repair the
   development repository, or a list, and make the snapshot again in a new folder. Missing `VERSION`,
   `NOTICE`, `THIRD_PARTY_LICENSES.md` or `LICENSE` is reported apart as "owner decision pending".

5. **Verify the snapshot:**

       bash tools/release/verify_snapshot.sh OUT

   A fresh clone must hold every file of the manifest with its SHA-256, compile, and pass the light checks the
   tree brings with it. The tests that need the sandbox and Blender, a dry start and a real run are separate
   steps and are not replaced by this.

6. **The owner reviews** the snapshot, scan report, excluded files, commit author and date. Confirm that
   the standalone snapshot includes the [Apache-2.0 license](../../LICENSE), the NVIDIA copyright line
   and all [third-party notices](../../NOTICE).

7. **Only then** anything public. Publishing is not part of this tooling. Publish the commit of the snapshot,
   never the development repository, and never a snapshot that was changed after its scan.

## The author line and the date

The snapshot's commit is written by `nano code2video harness release` with a local placeholder address, a neutral line that names
nobody. The real author line is the owner's decision: `--author-name` and `--author-email` set it, and the map
records what was used. The date of the manifest and of the commit is the day (UTC) of the candidate commit
unless `--date` names another; the commit is dated midnight UTC of that day so that the same input gives the
same commit.

## What the manifest is for

`RELEASE_MANIFEST.json` lists every file of the snapshot with its size, mode and SHA-256, and the git tree hash
of those files. It holds neither the source commit nor a local path. Anyone can check a copy against it with
`verify_snapshot.sh`.

## Limits

- The scan finds patterns. It does not judge prose, pictures or licences, and it does not know a private name
  nobody wrote into the private patterns. Pictures that carry metadata blocks are listed as notes: look at them.
- `.gz` files and zip archives (also `.npz`) are opened; other archives are binary files nothing looks into.
- A string that only looks random can be reported as a secret; a secret that looks like a word is not found.
- After any change to these tools run `python3 tools/release/selftest.py`.
