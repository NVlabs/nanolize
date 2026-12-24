# Library choices and sources

## Before builders start

With `assets: true` and `asset_scout: true`, each team builder gets its own `scout/list.json` and thumbnail
files. The scout looks for the name or catalogue group in an inventory entry or the package title.
A partial name has to cover at least half the name and include a word confined to that group in the
catalogue's names. For a prop it must include the last word. A brief can also supply a surface name or,
without an inventory, a prop. Tags and descriptions help rank matches. First the scout covers distinct
terms, then alternatives, up to six items. The limit is a reading budget for the first pass.

`match` records what triggered the choice. Shared words can still have different meanings and the
scout cannot tell a negated request from a positive one. Check the pictures. A rejection is as valid as
use. The builder answers in `out/choices.json`. The build record keeps missing answers distinct. The
scout makes no claim about what remains in a shot.

## In a delivered scene

With `assets: true` and `asset_ledger: true`, each shot check and each finish reads the actual saved file
after opening it again. Once the farm has been checked, look up a frame’s `shot` in `farm/ASSETS.json`
under `shots`. Its `blend_sha256` must be the one in `farm/out/<frame>.json`. A finish has its own report.
An adopted frame refers you to the source scene. Missing evidence is recorded in `unresolved`.

- `images[].matched` names a unique catalogue file whose bytes agree with the packed still. Its digest
  is in that row. `sources` has the page, provider, licence and physical size where known.
- `meshes[].declared` and `images[].model_material` rely on the tags of the kit’s appended meshes and
  materials. The images came inside a converted model. They have their own digests but no individual
  source files in the library. Check the model page for the whole object.
- The list covers library images and tagged geometry present in the file, including off-camera objects.
  It cannot establish which pixels used them or recover the origin of untagged geometry or baked data.
  Unpacked, unrecognised and changed images need review. Other providers in the installed index are
  flagged for review even when they have a licence record. The other lanes keep their own records.

For a cut across scenes, find the clip covering the frame in `film/edl.json`. Take its `scene` and
the shot id after the dot in `clip`. In `film/LICENCES.json` look under `scenes`, that scene, `library`,
then the shot id. The film collects this evidence from each scene's `lanes/LICENCES.json`, including
review points for unresolved sources. This covers whole shots even when the cut uses only a part.

The library is trusted operator input. A match identifies the catalogue record, without verifying the
provider’s rights claim. This is an audit. It gives no new permission to use an item.

## While packages are being built

In a team scene `asset_supply: true` enables the ledger and one request per builder. It needs
`assets: true`. The operator’s `assets_dir` and the worker’s `~/assets` (`BOX_ASSETS`) must be the same
library, prepared by `tools/library_fetch.py`. The local search reads its index. It accepts only Poly
Haven and ambientCG items with the expected source page and CC0 1.0 record.

Write a temporary file and rename it to `out/request.json` early in the session. For example

    {"kind":"pbr","tags":["wood","oak"],"fallback":"paint grain along the boards"}

All the words have to match the item id, tags, group or description. Use `pbr`, `model` or `atlas`.
The scheduler checks at the same time as the live set, normally every 30 seconds, and once more as
building ends. Its first reply stands through retries. Look for `~/work/supply/<package>.json` in the
session. Read the source, licence, physical size and file hashes or the reason for refusal. The
request and reply are also in `stage/2-build.json` under `asset_supply`. A changed or lost request is
reported. The file limit is 4096 bytes per request. This is a short query, never a program or URL.

After the reply arrives, a region can use the following code, where `paint_grain()` makes the substitute.

    import assets, supplied
    mat = supplied.take('BENCH', lambda item: assets.pbr('BENCH_top', item), paint_grain)

This rechecks the record and bytes against the read-only reply. Refusal, changed bytes or a load error
calls the declared fallback. A missing receipt or absent fallback is an error. Each use is recorded
under `requests` in the saved shot's ledger, separately from the evidence of what is in the file.
A reply alone says nothing about use. The kit cannot record a substitute built outside this call.
