# archive: real material, and the record that lets a film use it

**The rule.** An outside file enters a film only as an item of a manifest that records, for that file, the
sentence that grants the use, where it was read, and the digest of the file. Everything else stays out, and
what was looked at and held back is written down with the reason. This holds for photographs, scans, maps,
footage, recordings, fonts and motion-capture clips alike.

    P=~/blender/4.5/python/bin/python3.11; A=~/kit/archive/archive.py
    $P $A new M.json --pack "name"            $P $A add M.json FILE --id ... --class ... --quote "..."   (see the top of archive.py)
    $P $A reject M.json --what ... --url ... --reason "..."
    $P $A check M.json [--allow CC-BY] [--release]      # every item stands, files unchanged; exit 0 only then
    $P $A use M.json out/                               # every picture, sound, font, clip under out/ is an item of the pack
    $P $A credits M.json CREDITS.md
    blender -b SHOT.blend --disable-autoexec --python-exit-code 1 -P ~/kit/archive/blendcheck.py -- M.json     # what the saved shot loads

**Finding** (the archivist).
1. Go to the institution that made or holds the thing (an agency, a national library, a museum with an open
   access policy), not to a search result. The page of the item is the source; a re-poster is not.
2. Read the rights statement of the item itself, then the site's policy page, and copy the granting sentence.
3. Prefer the largest file offered and keep it unchanged; the film crops and grades its own copy in code.

**Deciding.**
4. Admitted without more: public domain (state why), CC0, an explicit grant for any use (quoted), and the
   SIL Open Font License for fonts. Classes: `PD`, `PD-USGov`, `CC0`, `GRANT`, `OFL`, and `OWN` for what
   the film makes itself.
5. Attribution licences (`CC-BY`, `CC-BY-SA`) are held back unless the film's brief allows them
   (`check --allow CC-BY`); then the credit line is part of the item and goes into the credits.
6. Government work: establish that an employee of the agency made it. A contractor's or a visitor's
   photograph on an agency page is not the agency's.
7. A licence read from an archived copy of a page, or from a readme instead of the site, gets `--recheck`
   with the reason. It passes for making the film and fails `check --release`: someone reads the live page
   before the film is shown outside.
8. People who can be recognised, trade marks and private documents are reasons to hold back even where the
   copyright is clear. Write the reason.

**Showing** (the director and the sessions).
9. Three kinds of evidence: a record of the event itself, a related record (the same type, another day or
   place), a reconstruction. The manifest says which (`kind`). A related record is never cut or captioned as
   the event.
10. A designed "document" is a reconstruction: class `OWN`, with `based_on` naming the facts it was drawn
    from, and the credits say "reconstruction".
11. Code loads a file through the manifest: `archive.path_of(manifest, "id")` raises for anything that is not
    an admitted item. Every saved shot is compared with the pack, byte for byte (`blendcheck.py`; `use` does the
    same for a folder of files). Generated pictures are the scene's own work and pass; so do packed ones, except
    a packed file that was loaded from the reference pack (`--guard ~/work/ref`): the build packs what a scene
    loads, and a reference picture stays a reference picture. A stranger does not stop the scene: it is written
    into the scene's licence record, and the film is marked as not to be released until it is gone.

**What the exploration found.** One archivist session gathered 83 files with their licence text in one
sitting; only one of the 83 entries was checked again by a second reader (it stood). Treat a pack as read
once: `credits` lists what must be read again, and a public release needs that done.
