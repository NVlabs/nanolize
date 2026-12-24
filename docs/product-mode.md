# Product mode: a run held to the video a repository renders

For a repository whose purpose is to render a video (a film made by code, an animation, a visualization):
`$nanolize <folder> product=video`. The run makes the code smaller while the film the project renders
looks the same as before, or, with `accept=exact`, is the same frame for frame. It asks for no capability
selection and has no Submit: typing the command starts it. A run without the option is what it always was.

**The default changed.** A product run used to hold the film frame for frame, and to hold every size the
project documents. Now a run without further options holds the film to look the same (`accept=visual`) and
verifies one command at one size (`sizes=one`).
`$nanolize <folder> product=video accept=exact sizes=all` is the earlier behavior.

The host agent follows the skill [nanolize-product](../nanolize/skills/nanolize-product/SKILL.md); this page says
the same for the owner of the repository.

## What it guarantees, and what it does not

**Guaranteed, for every declared command:** the delivered code, built from a fresh export on the same kind
of machine, renders a video that the job's mode accepts. There are three modes. The job settles one at
its freeze, and the first line of the result and of the report says which it was. A delivery in each of
them is `succeeded`.

- **Visual** (what a run asks for unless it says `accept=exact`): the film looks the same. The pictures
  that the encoder reads lie within fixed bounds of the original's pictures, the film is what the
  original's own encoder command makes of those pictures, and the sound, the streams' structure and the
  timing are bit-identical. "Visual acceptance" below has the bounds and says which projects can be held
  so; a project that cannot is held frame for frame, and the first line of the result says why.
- **Exact** (`accept=exact`, and a run whose film cannot be held visually): every decoded frame, every
  decoded piece of audio and every timestamp equals the original's.
- **Tolerance** (where the film is held frame for frame and the original does not render the same video
  twice): within the original's own jitter, as the next paragraph says.

Whether the file's bytes are equal as well is recorded as a fact and is no
requirement. A job never delivers a candidate whose video its mode does not accept: at worst it delivers
the original without the files the render never read.

**Where the original does not render the same video twice** (a random seed, an order of accumulation that
depends on threads, an encoder that is not deterministic), nothing can be held to an exact match. A job
that holds the film frame for frame then measures the original's own jitter over three renders and holds
the candidate within it: tolerance mode. Frames that the original renders the same every time must still
be equal, and so must the number of
frames, the timestamps and the streams' structure. A single honest render of such a project can lie
outside by chance, so a command whose render is outside the tolerance by what was measured alone (frames
or sound too far; never a difference of structure, of timing or of a frame the original renders the same
every time) is rendered once more in the same comparison, and is `different` only where both renders are
outside; its row then says `renders: 2`. A job that compares exactly renders once. The price: tolerance
mode is a statement of chance, and a candidate that is outside half of the time passes three times in
four. A delivery that passes within tolerance is `succeeded`
too, and the first line of the result and of the report says which mode it was, with two numbers: the
largest difference among the original's own renders, and the largest between the candidate and the
original.

**Not held:**

- Every behavior beside the declared commands: help output, messages for wrong arguments, sizes or options
  that no command declares, other entry points. The new edition may have none of it.
- Other sizes, in a run with `sizes=one`, which is every run that does not say `sizes=all`. One `full`
  command is declared, and the delivered code is verified at this one size only: other sizes, lengths or
  arguments were not rendered, and the delivered code may no longer support them. In visual mode the
  authors are told that only this one command's film is verified; where the film is held frame for frame
  they are told nothing of it.
- Equal frames, in visual mode. The film is not frame-identical to the original's: it differs from it by
  no more than the bounds. `accept=exact` holds it frame for frame.
- Other kinds of machine. The same source renders other frames with other compiler options or another
  instruction set; the contract is frozen on one kind of node and compared there.
- What only a player does with the file. A crop that the container alone asks for (Matroska's pixel crop,
  QuickTime's clean aperture) and Matroska's ordered chapters are not part of a fingerprint: it holds the
  frames and the sound as they decode, each with its time, and what the file says of its streams.
- Files the render never read. They are not in the new edition; the report lists them by directory.
- A size. A product run has no size target. It removes what the product does not use and merges what
  is duplicated, under rules that keep the numbers as they are; it rarely halves the code.

## Starting a run

    $nanolize <folder> product=video
    $nanolize <folder> product=video render="./render.sh 1920 1080"
    $nanolize <folder> product=video accept=exact sizes=all

- `render="<command>"` names the render command. Without it the host agent finds the commands in the
  README, the build files and the task configuration, writes them on the run page, and names them to you
  before anything runs them.
- `accept=visual|exact` (default `visual`) says what a candidate's film is held to: to look the same as
  the original's, or to be the same frame for frame.
- `sizes=one|all` (default `one`) says what is declared and verified. `one`: one command, the film at
  1920x1080 where the render command takes a width and a height, whatever the project's own film size is;
  the project's own film size where the command cannot render 1920x1080 (a fixed aspect, only a width);
  the command of `render=` as typed. Beside it nothing is declared but, where the project documents a
  way to render a part of its frames at the same size, that command with an even sample of its frames as
  the probe: no smaller size and no `space`. `all`: one command for each size or variant the project
  documents, a small form of the pipeline as the probe, and the values no author sees (`space`).
- `render_batches=N` (2 to 64; without it one at a time) lets that many render batches of the run wait or
  run on a scheduler at once ([Where the commands run](#where-the-commands-run)). What is verified does
  not change. It too is an option of a product run alone.
- `accept=` and `sizes=` are options of a product run alone, as `render=` is: without `product=video` each
  is an unknown option.
- These options go on as in any run: `agent=`, `model=`, `effort=`, `parallel=`, `account=`,
  `partition=`, `qos=`, `gpu_partition=`, `gpu_qos=`, `--cn`. `unattended=on` still says that nobody
  answers while the run goes; it changes nothing about the start of the job, which no product run waits
  for.
- These are refused, because the scope is what the render reads and the job holds the video and nothing
  else: `scope=`, `untested=`, `carry=`, `performance=on`, `pair=on`.
- `public=` and `index=` change nothing: a product run has no selection page and builds no structure index.

| typed after `product=video` | the film is held | what is verified |
|---|---|---|
| nothing | to look the same | one command at one size |
| `accept=exact` | frame for frame | one command at one size |
| `sizes=all` | to look the same | every declared command, and the hidden values |
| `accept=exact sizes=all` | frame for frame | every declared command, and the hidden values: the earlier behavior |

"To look the same" is what the run asks for. A project whose frames do not reach the encoder as picture
files is held frame for frame all the same, and so is, in this version, a block that declares a `space`
("Visual acceptance" below).

Typing the command authorizes nanolize to run the render commands and their build steps on the original
(a build step has the network only where the block gives it) and to start the job when stage 01 has ended. There is no confirmation and no option that adds one. A
wrong command costs one freeze: the trial of stage 01 renders every declared command once, and the small
form (the first full command where there is none) a second time, before the job starts, and the job can be
cancelled at any time.

## The product block

The commands are a block of the manifest, `product`. The host agent writes it; nobody writes the rest of
the manifest, which is generated.

    "product": {
      "kind": "video",
      "build": [{"argv": ["make", "-j", "8"], "timeout": 900}],
      "env": {"PATH": "/opt/toolchain/bin:/usr/bin:/bin"},
      "commands": [
        {"id": "film", "tier": "full", "argv": ["./render.sh", "1920", "1080"],
         "outputs": ["out/film.mp4"], "cpus": 8, "timeout": 1800}]
    }

That is the block of a run without `accept=` and `sizes=`. A run with `accept=exact sizes=all` writes:

    "product": {
      "kind": "video",
      "accept": "exact",
      "build": [{"argv": ["make", "-j", "8"], "timeout": 900}],
      "env": {"PATH": "/opt/toolchain/bin:/usr/bin:/bin"},
      "commands": [
        {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "384"],
         "outputs": ["out/film-384.mp4"], "cpus": 8, "timeout": 900},
        {"id": "film-1080p", "tier": "full", "argv": ["./render.sh", "1920"],
         "outputs": ["out/film-1920.mp4"], "cpus": 8, "timeout": 1800},
        {"id": "film-4k", "tier": "full", "argv": ["./render.sh", "3840"],
         "outputs": ["out/film-3840.mp4"], "cpus": 8, "timeout": 3600}],
      "space": {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"],
                "range": {"from": 320, "to": 3840, "step": 4}, "cpus": 8, "timeout": 3600}
    }

| field | meaning |
|---|---|
| `kind` | `"video"`, the only kind. |
| `accept` | Optional: `"visual"` or `"exact"`, what a candidate's film is held to. A block without it asks for `"visual"`. The host writes `"accept": "exact"` for `accept=exact` and no `accept` otherwise. |
| `commands` | 1 to 16 commands. At least one of tier `full`, at most one of tier `probe`. |
| `id` | 1 to 40 of a-z, 0-9 and `-`, a letter or a digit first. |
| `tier` | `full` (what a command is unless it says otherwise): a size that is delivered; every one must match in the end. `probe`: a small form of the same pipeline (a lower resolution, fewer frames), rendered often while the code is reduced; the delivery is held to it as well. Without a probe every comparison renders every `full` command; a film whose full render takes under a minute needs none. With `sizes=one` a smaller size is no probe: the probe is then the one command with an even sample of its frames, for a project that documents a way to render a part of its frames at the same size. |
| `argv` | The command, run with the tree's top as its working directory. |
| `outputs` | 1 to 8 paths below the tree, each a file this run makes. A file the repository commits is no output: the trial refuses such a block before it renders, as the review would, and taking the file out of the repository is the owner's to do; what else stands at an output's path is taken away before the run. No two commands write the same file, and no output lies below another. No path begins with `@pictures/`: the job keeps the packed pictures of a render under that name beside its outputs, and a block with such an output is refused. |
| `cpus`, `gpus` | The processors (1 to 1024) and the GPUs of one node that one run uses. A run that names `cpus` is confined to that many processors, on both sides: an encoder's threads follow the processors it sees, and its output with them. |
| `timeout` | Seconds for one run: 600 unless named, 14400 at most. |
| `env` | Variables for one command; the block's own `env` is for every build step and command. A name that starts with `NANOLIZE_` is refused: those are the verifier's own settings. |
| `limits` | `{"processes": N, "memory_mb": M}` for a render that needs more than a batch gives by itself. |
| `build` | 0 to 8 steps `{"argv", "timeout", "env", "network"}`, shared by all commands and run in the fresh export of each: every command of every render has an export of its own, so a slow step is paid once for each (`timeout` 900 seconds unless named). A step has no network unless it says `"network": true`, which is for a build that must download something: a candidate's build runs the candidate's own scripts, and with the network it could fetch what it is supposed to compute. A command never has it. |
| `space` | Optional: an argument of the render that the project documents over more values than the commands declare (a size, a seed, a scene, a duration). `argv` and `outputs` as a command's, with `{value}` where the value is written: in `argv`, and in `outputs` so that every value's file is its own (none is, or lies on the path of, a declared command's output). Exactly one of `range` (`{"from", "to", "step"}` of whole numbers, `step` 1 unless named) and `values` (2 to 64 distinct whole numbers or words). `samples`: how many values the job draws, 2 unless named, 4 at most. The space must leave at least 8 values that no declared command renders, and 4 for each of `samples` where that is more; where more than one value is drawn, every output names `{value}`. `cpus`, `gpus` and `timeout` (600 seconds unless named) are those of one render of a value. See "Values no author sees" below. A run with `sizes=one` writes none. |

How "the same" is decided (`match`) is not in the block: the job decides it when it freezes. `sizes` is
no key of the block either: it says what the host declares, one command or all of them and a `space`.

**A render runs on one node.** A command that asks the scheduler for nodes itself is not supported: a
batch of the job is one node, and the scheduler is hidden from what it runs. Such a render is declared in
its single-node form, and the run says so.

## What the run does

| stage | in a product run |
|---|---|
| 01 find the product | The render commands are found, shown on the page and written as the block. `prepare_product` renders every declared command once on the original under a trace, each in an export of its own, and the small form (the first `full` command where there is none) a second time: it says whether the original repeats, which files the builds and the renders of all commands read (the need set; what no command read is left out), and the units they fall into. That is what to expect; the freeze renders every command twice and decides. |
| 02 the product contract | The page shows the commands, their outputs and tiers, and the match. Nothing is selected and nobody submits; the job starts. |
| 03 freeze the print | Every command is rendered twice on the original, in two exports at different paths, and fingerprinted. The job seals what it holds the film to (`acceptance`: what was asked, the mode, and why the mode is not the one asked) and how two renders are compared: visual mode where that was asked and the film can be held so; otherwise two equal renders: exact mode. Two different ones: a third render, and tolerance mode. The intermediate videos the render leaves (the segments) are fingerprinted too, and the kind of node is fixed for every later render. |
| 04 reduce | The first candidate is the original's need set itself, and it is rendered and compared on every declared command before any author is called; where it differs or fails, the need set is widened (first by the tracked entries of the directories a step listed, then to every tracked file), and a first candidate that still differs with every tracked file ends the job before any author is called. Authors make one unit each smaller, in place, one call a unit: they remove what the product does not use, merge duplicates and simplify, and may not change the order of floating-point evaluation, the math functions, seeds, integer widths, the order of accumulation, the split of work between threads, or the compiler options. Once, after the first candidate's comparison, the original is rendered by each delivered command (with a declared `space` by the small one too) with its compilers and its Python interpreter counting what ran, each render within a time limit of its own: an author is told which functions of its own unit did not run, as a hint that the film decides. A render that fails with the counting leaves no hint and never fails the job. |
| 05 check | After every layer of units the probe is rendered whole in a fresh export and compared. Where it differs, the layer's units are taken one at a time on top of the last candidate that rendered the same: a unit whose change alone alters the video goes back to its author, twice at most, with what differs (which frames of which stream and of which segment, never a reference), and its change is put back when that does not help; the other units keep their reductions. Before delivery every `full` command is rendered and compared, and a unit that alters a delivered size is put back; where the probe then differs on what is left, the newest change that is left is put back until the probe and the `full` commands hold on the same files. Every verdict is a whole render: a quick check of one unit's segments alone is not in this version. In visual mode the units of a layer that is outside the bounds are chosen by what each saves for what it uses of a bound (Visual acceptance, below). |
| 06 deliver | The candidate on which every declared command, the probe too, is identical, within the bounds (visual mode) or within tolerance. |

**The trial says what the job would be compared by** (`acceptance` in its answer: `asked`, `mode`, `why`,
`because`, and `from` and `said` where one output of one command gave the reason). Where the block asks to be compared by the pictures its encoder reads (it does unless it says
`"accept": "exact"`) and has no `space`, the trial's traced render is asked for those pictures as the first
render of the freeze is, and `mode` is `visual` where every output of every command is encoded from picture
files by a step that writes the same film again and the compared command's two renders differ at most in
frames of the picture; else it is `exact`, with the reason as a code (`why`) and in words (`because`, and a
note). Where one output of one command gave the reason, `from` names the command, the output and the
render (`first`, the traced render of that command, or `2`, the second render of the compared command), and `said` holds what the renders' records said of it, as the job's contract would keep them: which of the things a trace does not follow the render did, why its trace log could not
be read (a log larger than is followed says so), what the pictures or the encoder step lacked. That is a
forecast from one render of each command: the freeze decides.

**The need set and the units come from the trace**, not from a person. The block's `build` steps are traced
with the command, as one graph: what a step reads is needed, and what it makes ties the sources to the
programs that render, so a project that compiles in a step of its own gets its units from that step's
reads. The units cover the wide need set
(also what a directory holds that a step listed), so that a first candidate that has to be widened needs no
new plan; the trial's `need` counts what was read, and its units count a little more. A program's own sources are a unit;
files that several programs read are a unit the others depend on; scripts and build files that only the
launcher reads are one more. Text files of the need set count as source whatever their suffix; its files
that are not text (fonts, textures, samples) are kept as they are and counted in no size. Where nothing
can be traced on the machine (no `strace`, or none that works where the commands run), the need set is
every tracked file and the units go by directory; the run says so, and nothing is left out by itself.

**A traced render is not given io_uring.** A trace does not follow what a program reads through an io_uring,
and a render that set one up is one whose trace says nothing certain (the job is then compared exactly,
`no_trace`). Node asks for one when it starts, whatever the project does. So in the renders that are traced
(the trial's, and the first render of the freeze; no other render is touched) the tracer answers that call
itself with "no such call", as a kernel without io_uring does, and the program goes on with reads and
writes a trace follows. A program that cannot do without it fails there: a command that ended by itself
without its film is then rendered once more from a fresh export, traced without the refusal, and what that
render says stands (a render that used an io_uring is compared exactly, as before). No time is asked for the
second render: where the batch's time ends before it has said anything, the first render's failure stands.

**What several units repeat is made one, before any unit's author.** A film of several scene programs
holds passages that were copied from one program into the next, and no unit's author may write another
unit's copy. So the job looks, without a model, for the passages of six lines or more that files of two
or more units hold alike (white space and comments aside; in a Python, YAML or make file the indentation
counts), and joins the files that share them into groups
that share no file; a group whose passages would save less than 400 characters is left as it is. Each
group has one author, who moves the group's repetition into one new file at a path the job names; the
file counts for one unit of the group, its host, and the group's other units are worked on after that
unit. Such an author may change the group's files and add that one file, and nothing else, and what it
hands in is measured by the group: its files with the new one may hold what the same files hold in the
original and 2,048 bytes. The groups' authors work at the same time, twenty at most, and what they left is
rendered and compared like a layer of units: a group whose change alters the video goes back to its
author, twice at most, and is put back when that does not help; the others stay (in a job that
compares visually, groups whose changes are within the bounds each and outside them together are
chosen as the units of a layer are). Where the job has a probe, what stayed is then rendered once by
the delivered commands, before any unit is worked on: a group whose change shows only at the delivered
size is put back there, without a repair, while no unit's reduction stands on it. The layer is then closed
for good: each unit's author is told which shared files its unit's files use and whose they are (the host
reduces its shared file, the other units leave it as it is), and a table of numbers that the group's files
repeated is no stored data in the shared file while it holds no more of it than they did. Where the video
differs at the delivered size, a group's change is taken alone as its layer left it, and each unit's change
on top of it: a unit's later change of a group's file is the unit's. The job looks once and closes the layer
once, whoever takes the two steps: its order goes by what the journal holds of them. The plan and the sealed
contract are not changed by any of it, and a job whose units repeat nothing goes on as before. The
measuring part runs alone on any tree: `python -m nanolize.product_passages ROOT [--manifest FILE]`.

**The recorded commands, run again.** An author runs the recorded steps of its unit
(`feedback.product.replay`) with one command in its workspace, `nanolize product-replay [STEP ...]`; its
prompt gives the line with the job's interpreter. The command runs the listed steps in their order, all of
them or those whose numbers follow it, each as the recording has it: its directory, its pipes, the files on
its standard streams. It prints one line a step, `ran`, `failed` or `not run`, with how the step ended, and
ends with status 1 where a step did not run (2 for an error of its own). A loop or a pipe of the author's own
returns the status of its last command alone: in a real run 23 of 24 replays failed behind an outer command
that said success. The command builds nothing: a step starts its program as it stands in the workspace, and
the author builds again what it changed. The command holds to three things. A command that the original's render ended by a signal
has run only where a signal ends it again. No file of the workspace is removed: where a file that a step is
to write stood there before and is still that file afterwards, the step is `failed`, and the author removes
the file and runs the step again (a build tool that writes only what is missing is so failed over its own
earlier output; while a step runs, the time of such a file is set back ten seconds, so that a write shows on
a file system that keeps whole seconds, and is put back where the step left the file). And no value of a variable of the original's render is handed to an author: the steps run in
the environment the author starts the command in, with the contract's declared one over it; a variable that
the project's launcher itself gave a step is told by its name, and the step's line names it; only a value
that is a path of the project's tree is given, as the place of the workspace it is. A step that the recording
cannot run on its own (a word of it names a place of the job's, the launcher itself wrote into its pipe) is
`not run`, and so are the steps behind one that did not run. Of the files a step writes the list names twenty
at most, and the line says how many were not looked for. The replay is the author's own aid, as its renders
are: what holds a change is the job's comparison.

**Where the changes of one layer meet.** The authors of a layer write at the same time, each in a workspace
that holds none of the others' changes, and the job puts their changes together afterwards. Each change can
render alone and the layer not: in a real run two units each made the same folder, each author took its copy
out, and the render of the two together failed where nothing made the folder, with no word from the step that
could not write into it. So every author is told that other units may be written at the same time, to keep
what its own files do even where another unit's files do it too, and not to let a write whose failure the
original would have shown fail without a word. Files with the same bytes an author merges inside its own unit
alone: where the other file is another unit's, each keeps its own. The call for a group of repeated passages,
whose task is to write once what files of several units repeat, is told that to keep what its own files do
where another unit's files do it too is not said of its passages: every file that holds one is that call's.
And the recorded commands an author is pointed to are the original's: a kept change of another unit can have
removed or renamed a script one of them names, and the author is told to leave such a file missing (a hand-in
that holds it again is refused) and to run the declared commands. That refusal is all the job holds an
author to here; the rest is told, and the job does not look whether a recorded command still runs: a layer
whose changes do not render together is found by the comparison alone, and taken apart unit by unit.

**What a repair is told of a command that failed.** Where a declared command fails on a candidate, the repair
call's feedback says how it ended (`reason`: its own failing exit, the command's time limit, a limit of the
job with its name, a declared output that is none with the outputs' paths, a program that could not be started
with the first line of why) and gives what the command itself printed there: `stderr` and `stdout`, each where
it wrote to it, twelve lines of 240 characters at most. A line is what a line break ends; of a line that was
rewritten in place, as a progress display does, the last state counts; of a longer line the beginning and the
end are given; and a first line that the record's cut began in the middle of is left out where there are
others. A path into the export's tree is written as the author's workspace has it. The rest of an export's
directory and the job's own places (its state, the original's checkout, each by its real name and by the name
the job was given) are not told where they begin a path; a path begins a word, or stands behind a flag of one
letter or an `@` that begins the word (`-I/...`, `-o/...`, `@/...`: a compiler's line joins them). A place
named in a third way, a path joined to a longer flag (`-isystem/...`) or to a letter of a word, a path below
a directory whose name holds a space, a bracket or a plus sign, and one that a program broke over two lines
are not recognised, or not whole; and a name of the project's own that begins with `@/` and a private
place's path (an alias `@/app/...` where the original lies at `/app`) is taken for that place. Colour
sequences and characters a reader does not see are taken out. Never of a
hidden value's command, and nothing of what a build or the original's encoder step printed. The job keeps the
first 4 MiB of what a run prints, and of that the last 2,000 characters of each stream: of a run that printed
more, the lines are the last that were kept and not the run's end, and the feedback says so (`cut`); the end
of such a run is not kept yet. Where the job itself ended the run, the lines are what it had printed until
then and name no cause, and the note of the feedback says so.

**The product must be computed.** A candidate may not bring a file that is not text (a video, an image,
audio, a compiled program, any binary data) where the original has none, nor a text file that is mostly
literal data and holds more of it than the original's. And a unit's files may not hold more information
than the same unit's files in the original: compressed, they are at most the original's size and 2,048
bytes, and all files together at most the first candidate's. A stored video costs at least its own
compressed size however it is written, and a reduction never has to add information. A candidate's render
sees no reference: it runs in a fresh export, without the network,
away from the job's state, the original and the reference renders.

**Values no author sees (`space`).** Those rules cannot see a product that is smaller than the code a
candidate removes, nor a candidate that computes only the declared arguments right. Where the block declares a
`space`, the job holds its candidates to renders that no author has seen. At its freeze it draws `samples`
values of the space from a secret of its own, renders each on the original as it renders a declared
command (what those renders read joins the need set) and seals their prints. A value that a declared
command already renders, by its command line or by its file, is never drawn. A draw is unknown only among
clearly more values than are drawn: a block whose space leaves fewer than 8 values beside those the declared
commands render (or fewer than 4 for each one it draws) is refused when the manifest is read, and so is a
range that no reader could count (a number beyond 2**53). Nothing names a drawn value:
the sealed contract keeps a commitment to the draw and the prints by their order, no event, result or
verification bundle holds a value, a command line or a path of one (the bundle states how many values the
job is held to and the commitment), and no author is told one. What an author is told is that the film is
also compared at other values of the documented argument, with the argument and the values the block
allows: it may render any of them itself, and a unit that renders the declared commands and not the other
values is put back whole at the end. That matters to an owner. Before authors were told, they fixed the
code to the declared values, which only the last comparison found: three of the sample film's five units,
and the one unit of a Python repository, were put back and their reductions lost. What the job is about to deliver is rendered at the same values,
and a hidden command decides like a declared one: the result lists it as `hidden-<n>` with its
status, without its frames, its picture size or its files, and a delivery is not `succeeded` while one
differs. While the work goes on, a comparison of the delivered commands leaves the hidden values out, so
that no candidate is rendered at a drawn value before its authors are called again; of a difference there
an author is told one number, how many hidden values differ. Where the job can no longer open its commitment (its secret is gone, the block is another), the
hidden commands are `not_compared` with the reason `space_changed`, which is never the candidate's
failure. The trial renders no value of the space: a value that the original cannot render fails the
capture at the freeze, the job ends there, and its product contract names the value to the owner. A
capture that gives no reference forgets the job's draw: its next capture draws anew. So a
`space` holds only values that the project documents. A block without one is held to its declared
commands alone, and the run says so. A run with `sizes=one` writes none: it is held to its one command, and
the delivered code may no longer support another size.

**A job that cannot go on.** Where the machine gives no answer (a comparison that no node, tool or sandbox made, a
step that is refused where it stands, too little time left for the comparison a delivery needs), the job does
not fail: it waits for its owner (`paused`, `waits_for` `product_paused`) with every candidate, comparison
and reduction kept, and a resume takes the step again. Two things end a job at once, since no resume mends
them: a kept reference that is no longer the one the job sealed, and a record of the hidden values that is
gone or no longer fits the block. No candidate is at fault in either, and a new job is started, which renders
its own reference and draws its own values.

## Visual acceptance

A run asks for it unless it says `accept=exact`. The job then holds a candidate's film to look the same
as the original's, and not to equal frames: the delivered film need not be the original's, frame for
frame.

**What is compared.** The pictures that the encoder reads, the candidate's against the original's: the
frames as the render stores them before the film is made of them. They are compared before the encoder
because an encoder spreads a small difference of a picture over the film. Three things are held beside
the pictures: the candidate's film must be what the original's own encoder command makes of the
candidate's pictures, and the sound, the streams' structure and the timing must be bit-identical.

**A candidate whose film is the original's.** Nothing of it is measured, and one thing is still asked of
its render: that it left the pictures the encoder is given, every one of them as a file, the first of
the original's size and pixel format. A candidate whose render removes its pictures once the film is
made (where the original's render leaves them), or writes them in another format, renders the right
film today, and every later change of its
code could no longer be measured; its command is `different`, and its author is told which pictures are
missing (the first five, and how many there are) or what differs. Only the first picture is opened for
this (about half a second whatever the film's length; packing all of them, as a measurement does, took 7
to 11 seconds and 341 MiB for 96 pictures of 1920 by 1080 when it was tried). So a later picture of
another size or format, one that cannot be read, or pictures that the render wrote again with other
content once the film was made, are not seen while the film is the original's: they are seen at the
first change that makes another film, when the pictures are packed whole and measured. Where the first
picture could not be opened for a reason that is the machine's (the program that reads it was ended
without a word, or had no memory), the command is `not_compared`, as for any measurement that was not
made. This is asked only in a job whose reference kept the encoder's own files (the next paragraph): a
job that was frozen before and is resumed is held as it was, at both.

**The encoder command and its own files.** The command that is run again is the original's, with the
original's own files. What that command read or started beside the pictures (a list of the frames, a
table, the sound, a script) is kept at the freeze: a copy of each file as the original's render left it,
its bytes and its mode, beside the reference's pictures and out of every command's sight. A comparison
runs the command on the candidate's pictures and on copies of those kept files, whatever the candidate's
tree holds at their paths. So a candidate that changed such a file, or whose render writes it with other
bytes, is measured like any other, and its film is still held to what the original's command makes of
its pictures. The two films are compared as every film of a job is, by what a decoder shows of them: the
frames, the sound, the streams' structure and the times. The file's bytes are not compared: a comment in
the container is not held. A changed file that alters the film is refused (`re_encode_differs`, and the
author is told which files the command reads that its candidate holds with other content), and one that
does not is no difference. The delivered code then holds its own version of that file, and what the job
shows of it is that the film it renders is what the original's command makes of its pictures. A kept
file that is not what the freeze recorded of it, its bytes or its mode, or that is gone, is given to no
command: that comparison is not measured, and no candidate passes on it. A job that was frozen by a
version that kept no copies holds the older rule: a candidate that changed such a file is refused
without being measured (`input_changed`). The copies are kept only where the batch that freezes runs
this version: a job whose freeze ran on a node with an older one is such a job, whatever its host runs. What the copies cost: their size once on disk (the first
render's stay), and each comparison reads them once and copies them once (a long sound track is that
much more on disk and that much more to read).

**A film that is carried into place.** A render may encode the film under another name and then move,
copy or wrap it into its declared place, by a command or by a rename of its driver's own. The command
that is run again is then the one that read the pictures, and it alone: nothing that carried the film
after it is ever run again. That the carrying left the film as it was is shown and not assumed: the film
at the declared place has to be, by what a decoder shows of it, its streams' structure and its times,
the film that command writes, of the original at the freeze and of every candidate. A move, a copy and a
wrapping into the same kind of container without encoding pass. A second encoding, a filter, sound that
is joined afterwards and another kind of container do not, and the job then holds the film frame for
frame (`film_changed`, `film_joined`).

**The bounds, version 1.** Fixed numbers, the same for every job; no job and no author changes them, and
the sealed contract names the version. They are measured on the pictures, in levels of 8 bits (0 to 255):

| figure | what it catches | bound |
|---|---|---|
| The largest block: the picture is cut into blocks of 16 by 16 pixels, and each block's mean difference is taken. | A small thing that is gone, a patch of another colour. | at most 2 levels |
| The mean of the block differences. | A film that is lighter, darker or tinted all over. | at most 0.5 levels |
| The mean pixel difference. | Fine lines, texture and grain, which leave a block's mean as it was. | at most 1 level |
| The pixels that differ by 8 levels or more: in any of their channels, each pixel counted once. | Many pixels that are far off. | at most 0.5 % of a picture's pixels |
| Flicker: the largest block of what the difference changes by from one frame to the next. Flicker is not held at a quick command (tier `probe`): its pictures may be a sample of the film's frames, and what changes between two frames that are not neighbours is no flicker. It is measured and recorded there, and every delivered command is held to it. | A difference that jumps from frame to frame, which shows more than one that stands still. | at most 2 levels |

A command whose pictures lie within every bound passes as `within_bounds`; one whose film is the
original's frame for frame is `identical`. Each comparison is made against the original's pictures, never
against an earlier candidate's, so differences do not add up over the layers.

**Where a bound is wider.** One thing widens a bound, and only for the output it was measured on: where
the original's own renders of a command do not give the same pictures twice, a figure of that output is
held to one and a half times the largest difference among those renders, where that is more than the
version's bound. The seal keeps the numbers for each output (`limits`: the `bound` that holds, the
version's `fixed` one and the original's `own` reading), the freeze's event says it, and an author reads
the bound that holds in `feedback.product.bounds`. The result says it too: `not_held` names the commands
that were held to a wider bound and the figures, and the first line says of the largest share that was
used which command it was read in, where the manifest declares several, and whether its bound is the
wider one. A quick command's share is of the quick command's film, not of the delivered one.

**A render that removes its own pictures.** A render script often writes its frames into a scratch
directory, encodes them and removes the directory when it ends, and often names that directory by its
process's number, so that it has another name at every run. Such a film is held by its pictures all the
same. While a render's command runs, the job gives every file the command writes into its tree a second
name in the render's own files, which no command sees (it is told of them by the system, inotify, and
nothing of the render is wrapped or changed): the pictures are still there when every process of the
render has ended. The first render of the original is kept so in every job. Where the files its encoder
read had to be taken from what was kept, the sealed plan of that output says so (`kept`), and every later
render of the original and of a candidate is kept the same way; a directory of the plan is then also
found under the one other name at the same place of the tree that holds all its files. A candidate of
such a job has to write the pictures and may remove them as the original does; one that does not write
them is `different`, with the pictures named. Only what a render's command writes is kept: a file that a
build step wrote and the command only removes is not. Where what a render wrote could not be kept (a
system without inotify, a tree of more directories than one keeper watches, events that the system
dropped, a disk that runs short of room), nothing is read from what was kept: the freeze holds the film frame for frame, with the reason the tree gives and
the cause beside it, and a candidate's comparison is `not_compared`, never `different`. A job whose
original leaves its pictures in place is kept in its first render alone and compared as before; a
scratch directory that it names anew at every run and leaves in place is found the same way, in the
tree. A scratch directory outside the tree (the system's temporary directory) is not kept.

**Where it applies.** Only where the project stores its frames as picture files before it encodes them.
Where it does not (frames piped to the encoder, a film written directly), the job holds the film frame
for frame and says so: the mode is then `exact`, and the first line of the result names why. Such a job
compares as a run with `accept=exact` does: exactly, or within the original's own jitter where the
original does not render the same video twice. A film is held so as well where its pictures cannot be
measured, where the original's own renders differ in more than their pictures and, in this version, where
the block declares a `space`: a run with `sizes=all` that declares one is held frame for frame. The
sealed contract's `acceptance` has the reason as `why`:

| the code in `why` | the job holds the film frame for frame because |
|---|---|
| `no_pictures` | the frames do not reach the encoder as picture files |
| `pictures_removed` | the render removed the files its film was encoded from before it ended |
| `pictures_outside` | the encoder read no picture inside the project, and read files the render wrote outside it |
| `film_joined` | the command that wrote the film read no picture, and made it from what earlier commands made of the pictures |
| `film_changed` | the render changed the film after it was encoded from the pictures |
| `input_from_pictures` | the encoder also reads a file the render made from the pictures, as a second pass does |
| `no_encoder_command` | no recorded step of the render makes the film from the pictures |
| `encoder_not_repeatable` | the encoder does not make the same film of the same pictures twice |
| `no_trace` | the renders were not traced, or did what a trace does not follow, so what the encoder reads is not known |
| `pictures_unreadable` | the pictures the encoder reads cannot be packed and measured, or are not the same number, size and format in every render of the original |
| `sound_not_repeatable` | the original's own renders differ in more than the frames of the picture |
| `hidden_values` | the product declares a `space`, and its hidden values are not compared by pictures |
| `not_measured` | whether the film can be held by its pictures could not be found out where the original was rendered |

What a project can change so that a later run is compared by its pictures: write the frames as picture
files inside the project and encode the film from those (`no_pictures`, `pictures_outside`); leave them
where the encoder read them until the render has ended (`pictures_removed`); let the one command that
reads the pictures encode them, with the sound, into the film (`film_joined`), and do no more to that
film afterwards than move or copy it into place (`film_changed`); encode in one pass
(`input_from_pictures`); write each frame as one still PNG picture, with no `eXIf` chunk or with one that
holds a print resolution alone, as a renderer writes it (`pictures_unreadable`: the trial's `said` names
the picture and what it holds); and, where the trace did not follow the render because a browser's own sandbox
was on, turn that off inside the job's sandbox (`no_trace`). The trial's `because` and the freeze's
event say this with the reason.

**What is sealed.** `acceptance` of the job's contract: `asked` and `mode` (each `visual` or `exact`), in
the mode `visual` the version of the bounds (`bounds`, 1) and where they are measured (`at`: `pictures`),
and `why` where `visual` was asked and the mode is `exact`. A job never holds less than was asked: a run
with `accept=exact` is held frame for frame.

**What an author is told.** Which texts an author reads follows the mode the job sealed, not the one
that was asked: in a job that holds the film frame for frame every text is what it was. In visual mode
the prompt says what the pictures are held to and what that opens: the order and grouping of a
floating-point expression, the mathematical functions, the widths of integers, the order of
accumulations and the split of the work among threads may change in code whose values reach the
pictures, as far as the pictures stay within the bounds. Four things stay as they are in every
candidate: the seeds, the compiler with its options and libraries, the encoder's command, and the names,
number, order, size and format of the pictures the encoder is given. An author is given numbers and
never a picture of the original's render or a pixel of one: the bound of each figure
(`feedback.product.bounds`), what the candidate it starts from already uses of them
(`feedback.product.used`) and, where its change is sent back, for each output the largest share of a
bound, each figure's reading against its bound, the pictures that read most and the ranges of pictures
outside, and where its pictures are another number, size or pixel format than the original's, the two
values of each. It can measure its own change: it keeps what its render writes before the change and compares
the pictures of a later render against them with `nanolize product-measure <kept> <new> --json` (Commands
for use without a job), which prints the same five figures under the names its prompt gives them.

**Units that do not fit together.** In visual mode the changes of a layer's units can be within the
bounds each and outside them together, so which of them the job keeps is a choice. Where a layer's
candidate is outside, each unit's change is compared alone; the changes that are within the bounds
alone are put in the order of what they save (the bytes the change took out of its files) over what they
use (the largest share of a bound), the largest first, and before all of them the changes that the
pictures do not show. The job then compares the longest beginning of that order whose shares add up to at
most one bound; the shares need not add up, so where that candidate is outside its last unit is taken out
and the rest compared again, and after two such candidates the first unit of the order is kept alone.
Every unit that is left out is put on top of what is kept, one at a time: it
is kept where the candidate stays within the bounds, and otherwise goes back to its author once, with the
readings of the candidate that holds its change, and is put back where that does not help. A unit whose
change is outside the bounds alone goes back to its author as in any job, twice at most. What this costs
in renders, for a layer of n changed units: n for the units alone, one for the units kept together (one
more for each unit taken out of them), one for each unit that was left out, and one after each author
call; a layer that is within the bounds costs one, as before. Taking the units one at a time, as an
exact job does, costs n and those after the author calls: the order costs one or two renders more and
keeps, of changes that do not fit together, those that save the most for what they use. Whatever the
comparisons answer, settling a layer of n changed units costs never more than `n * (2 + 2) + 2` renders
after the layer's own.

**Where that choice is made, and where the first change keeps the bound.** The choice is made in one
place: among the units of one layer that were written at the same time (20 at most: a larger layer is
written in groups of 20, and the groups of repeated passages are a layer of their own before the units),
by the pictures of the command the layers are compared with. Between layers, and between the groups of 20
of one layer, there is no choice: a later unit is written on the candidate that holds the earlier
changes, what those use of a bound stays theirs, and a later change that does not fit on top of them goes
back to its author, twice at most, and is put back where that does not help, whatever it saves. In a job
with a quick command the layers are compared with the quick command alone, so the choice reads the quick
command's shares and not the film's. The delivered commands are compared once at the end; where a film is
outside a bound there, the changes are put on again one at a time in the order they were written, each
kept where the candidate stays within the bounds and put back whole where it does not: none is measured
alone and none goes back to its author. The same changes with the same readings of the film can therefore
end differently in a job with a quick command and in one without. This is a limit of the order as it
stands; the authors of a visual job are told it.

**What it does not show.** The bounds measure a distance and not a meaning: a thing replaced by another
of like size and brightness can lie within them. They are bounds on the pictures the encoder reads and
not on the decoded film: an encoder command with a strong filter of its own can make a small difference
of the pictures a large one of the film. The numbers are an estimate that no viewer calibrated,
and on a slow gradient of one colour the eye is finer than they are. Where a delivered film shows a
difference that matters, run again with `accept=exact`.

## Where the commands run

On a machine with a scheduler the renders go to a compute node, one batch a node, under the account,
partition and QOS of the run (`account=`, `partition=`, `qos=`, or what the host agent finds). A batch
is one command of one render, in an export of its own: it asks for that command's `cpus` and GPUs and for
the time of the build steps and of the command, with ten minutes for reading what it wrote and five for
the export. The trial before the job sends its renders the same way: every declared command once and the
compared one a second time, each a batch of its own, one after another.
Without a scheduler they run on this machine. Each side is built where it is rendered, in a fresh export
of its own commit; a program built elsewhere is never run.

**Several batches at once.** The batches of one step are sent one after another, each when the one before
it has answered. A run started with `render_batches=N` (2 to 64) has `"render_batches": N` in its
`check_executor`, and in the executor its trial is given: up to N batches of a step are then outstanding at
once, in the queue or on a node, each a scheduler job of its own, and a batch counts until the scheduler has
let its job go. The steps are the trial, each render of the freeze (two, or three), each comparison of a
candidate, and the renders that count what the original runs. What is concluded is what the batches give one
after another. One batch of the trial, and of the freeze's first render, is sent alone, since it says which
kind of node the others are held to: the one whose command has the shortest `timeout` (of the commands that
ask for GPUs if the first one does, and for none if it does not), so the others wait as short as they can,
and where it renders nothing no other batch is sent. The trial's second render of the compared command waits
for its first; the answers are read in the declared order; and the first batch that rendered nothing ends
the step as it does one after another, the batches behind it being cancelled. A job that is stopped or cancelled
cancels the batches it has outstanding, and what a killed worker left with the scheduler is cancelled and
waited out before the job's next render batch, or the next trial's, is sent. Nothing changes without a
scheduler, and nothing for the authors' own renders.

`gpu_partition` may name several partitions, separated by commas (`gpu_partition=a,b`): the scheduler
starts a batch in whichever of them has room first, and a batch asks for no longer than the shortest of
their time limits. A batch of the trial may wait in the queue as long as the executor's `queue_timeout` says
(600 seconds without it).

**The authors' renders and the machine's memory.** An author's own renders are not such batches: each
author builds and renders in its own workspace on the machine the job runs on, before its change and after
each, and the authors of one layer work at the same time (four, eight with `parallel=on`), in the memory the
job's own process may use: the machine's, or less where a control group the process is in has a limit, which
is how a scheduler's grant for a batch shows. A grant that a scheduler keeps without a control group is not
seen: the job then plans by the machine's whole memory. Where that memory is a batch's, running out of it
ends the job, not one render. So the freeze measures what one render of the original holds: the most
megabytes its processes held together at one look, the looks two seconds apart (`memory_peak_mb` in each
command's `reference` of the sealed contract, the largest of the renders). A group of authors is then no
wider than the renders that fit: an author is planned as 1.25 times the figure of the declared command that
held most, in nine tenths of that memory, and one of the renders that this holds is kept spare, for an
author that runs a second render all the same; where that leaves none, one author works at a time all the
same. With a render of 21 GiB, 160 GiB hold five, so four authors work at a time; 96 GiB give two, 64 GiB
one. The group's event says when memory made it narrower, with the numbers (`product_authors_narrowed`), and
so do its result (`memory`) and the run page's line of the group; the flow view's row "Groups of authors"
gives the settings' width all the same. An author that works alone (a layer of one unit, a repair) is not
asked about: nothing is said where its render does not fit. Every author is told that others build and
render on the machine, whether or not it can see their processes (a session has a process space of its own
only where the machine and the author's program give it one), to run one render at a time, to stop only
what it started, by its own process id or its own tool for a command in the background, and, because a
render may be several processes, to see that all of one it stopped have ended before it starts the next;
nothing holds an author to that: where two or more authors of a group each run a second render, the job
can still run out of memory.

What the measure does not see: what a render held between two looks, the pages of files the system keeps
for it, what it writes into a memory file system (`/dev/shm`; an author's session may have such a `/tmp`,
and what a render writes there is memory until it is removed), memory on a GPU, and the build steps. What it
counts too large: memory that a render's processes share is counted for each of them, so a render of forked
workers reads larger than it is and its groups are narrower than they need be, never wider. What is not
planned for: a render at another value of a space than the reference's, which may hold more, and a machine
with more processors than the reference's batch had, for a renderer that starts a worker for each. A job
that was frozen before the measure existed, a system whose processes cannot be read and a render too short
to be looked at leave a group as wide as its settings say.

A render runs only inside the sandbox, on both sides: an unconfined candidate could read the reference that
the job keeps. So the nanolize server, which starts the trial and the job, and the place the commands run at
need a sandbox program (`bwrap`) on their `PATH`; without one nothing is rendered, and the trial and the job
say `sandbox_missing`. Inside it a render sees the machine's temporary directories (`/tmp`, `/var/tmp`, the
account's `TMPDIR`) empty: a toolchain or an environment that lies there is not found.

The fingerprints are taken with the verifier's own `ffmpeg` and `ffprobe`, the same for both sides, never
with a copy the repository brings: `NANOLIZE_FFMPEG` and `NANOLIZE_FFPROBE` in the environment of the
nanolize server name them, and otherwise an absolute directory of the `PATH` does. Their version and their
build are part of the sealed contract, and fingerprints of two decoders are never compared. The two programs
run under limits of their own (memory, processor time, no file written), not inside the sandbox.

The product is a film: a video file, with its sound where it has some. A still picture, an animated picture,
a file whose transparency the decoder would drop, frames of more than one size in a stream, a stream that
begins after the file's start and a movie that plays at another speed than 1 are refused, each with a
sentence, and so is anything the two programs report while they read the file.

## The result and the report

The job's result has a `product` block: `match` (`exact`, `tolerance` or `visual`), what the job held the
film to (`acceptance`: the record of "Visual acceptance" above), one row for each command (`id`,
`tier`, `status`, `bytes_equal`, `frames`, `audio_units`, `seconds`, `picture`), what a pass within the
bounds used of them (`visual`, only where a command passed within the bounds: the bounds' version and, for
each figure, the reading, its bound and the share of the bound that was used), what a pass within tolerance
was held to (`tolerance`: the `factor`, 1.5; how many `commands` passed within it; the largest difference
among the `original`'s own renders and the largest of the `candidate`'s from its nearest original, measure
by measure), the units with their sizes before and after and whether each was `reduced`, `unchanged` or
`reverted`, the sizes (`size`: the original, the need set, the delivery), what became of the passages
that several units repeat (`passages`: the groups found, `kept`, `reverted`, `unchanged` and sent back to
their author, each group with its units, its shared file and its tokens before and after; null where the
job did not look), what is not held (`not_held`) and
the files left out (`left_out`, by directory). A product job has no size target: its result has no
`budget_status`, its `size` no `target_tokens` and no `target_met`, and `size_target_policy` is `none`.

The first sentence of the result's `summary` says the mode. In exact mode: every render of the delivered
code is identical to the original's, frame by frame. In tolerance mode, where a command passed within
tolerance: every render is identical or within 1.5 times the original's own differences, with both figures
of one measure, the original's own and the delivered code's; where every render was identical all the
same, it says that no tolerance was used. In visual mode: every render is identical or looks the same,
with the version of the bounds, the command that was verified and its picture size where the block
declares one command, and the largest share of a bound that was used; where every render was identical
all the same, it says that no bound was used. Where a visual acceptance was asked and the job held the
film frame for frame, the sentence names the mode it was held in, what was asked and why it was not used.

Every declared command decides: the probe, the `full` commands and, where a job holds some, the hidden
ones. A delivery is `succeeded` when each of them is `identical` on the delivered code,
`within_bounds` in visual mode, or `within_tolerance` in tolerance mode. The gap `product_not_identical`
(a declared command is `different`,
did not build or failed) makes it `delivered_with_failures`; the gap `product_not_compared` (a declared
command has no comparison on the delivered code), `unstable_observations` (a command was compared both
ways on the same code: once it held the product, once it did not) and a size that was not measured make
it `completed_with_gaps`. The job itself chooses no delivery whose video differs or was not compared: it
falls back to the last candidate that rendered the same, and the job's `deliver` tool refuses such a
candidate with its gaps. Only its owner can have one delivered, by hand and with the explicit word
`require="any"`; that delivery is `delivered_with_failures` or `completed_with_gaps`, never `succeeded`.

The report opens with the table of commands, then the code size (the original, the need set, the
delivery) by unit, then what is not held. Its claim is that these commands render the same video on this
kind of machine, or in visual mode one that looks the same within the bounds, and no more: nanolize never
states that two programs are equivalent.

Where a render was compared at its pictures, the report also has, for each output file, what that
comparison found and a row for each figure: its largest reading, its bound, the share of the bound, the
frames where it read highest and the frames outside the bound. These frames stand right after the report's
table of visual mode (what a pass within the bounds used of them), and each figure is named in the same
words there and here. Where that table already states an output's own reading, bound and share of every
figure (one output passed within the bounds), the output's rows do not state them a second time: they
name the worst frames and the frames outside the bound. A render outside the bounds has no such table,
and its rows state its own readings. A frame is named by its number in the order
the encoder reads the pictures, from 0. For the worst frames of one figure (the one that used the most of
its bound; three frames at most) the report shows pictures: the original's and the delivered code's side by
side, the two in one place with a button that switches between them, and their difference multiplied by a
stated number. The pictures are evidence for a reader. Nothing on the page confirms or decides anything.

The pictures are copies in the report's site (`evidence/<command>/<16 hex>/frame-<n>-<side>.png`) of the
files the comparison left in the job's `product/evidence/`. They are the pictures of the comparison the
delivery was decided by, whatever was compared after it: the row of a comparison names the folder its
pictures were written to (`evidence_at`, one folder of each comparison below the folder of the output),
and the report reads that folder. The name is one bare name of a folder; a row that names it in any
other way has no pictures in a report, and the name itself is in no report. A row that names no folder
is read in the folder of the output itself, which holds the pictures of the newest comparison alone. The
job names a comparison's folder by the first 16 hex digits of the commit that was compared: a comparison
of other code writes beside it, the same code compared again replaces its own pictures once it has new
ones, and nothing is pruned, so the job's private state grows by a few pictures for each comparison. In
every case a file is copied only where its bytes have the digest the row recorded. It must also
be plainly one still PNG picture and fit (16 MiB a picture, 96 MiB a report): its header names a
picture of at most 16384 pixels a side that is not interlaced, its picture data are exactly the rows
that header names, and it is no animation. The copy holds the picture's header, palette, transparency
and picture data and nothing else of the file: no text, and no other chunk whatever it holds.
A frame is shown with its three pictures or with none, and the page says
how many frames it does not show and why. Where the comparison could not write its pictures, the page
says that; why is in the job's own record and in no report. The frames are of the commands the job's block declares, in
the order and under the tiers of the report's table of commands: nothing of a hidden command is shown,
and nothing of a command that table does not have. A report with pictures
says that frames of the film are included. A delivery that has none of these records has the data it
always had (`data.json`, `evidence.json` and `metrics.csv` of its report; `product_evidence.py`).

**The pictures are never published.** They are frames of the film, the original's and the delivered
code's, and they stay on the machine the job ran on: in the job's report (`report-site.json` in the job's
directory names its folder) and at the run page, which listens on this machine alone. A report that is
published holds no picture of the film. A job that was started with `report_repository` publishes its
report to that public repository at its delivery, as every job does; where the report holds pictures,
what it publishes is a copy of the report without them. The delivery makes that copy beside the report,
with a repository for reports or without one (`published_site_dir` in `report-site.json`). It is a report
site of its own, with its own manifest and its own report id. It names the worst frames by their numbers,
says in the frames' place of how many frames the comparison wrote pictures and that the report the job
keeps shows them or says why not, and says as every report without pictures does that no media is
included. `publish_report_site`
(the tool and `nanolize report-publish`) refuses a site that holds pictures and says to publish that
copy. There is no setting that publishes the pictures.

Where the delivery's `product` block holds them, the report also says how many lines of the original never
ran while the named commands rendered it (`coverage`: by unit, of the lines that hold code; a unit the
counts say nothing of is "not measured", and so are counts that do not add up), which is a hint of what
no render ran and not of what the job removed, and the groups of passages that files of two or more units
repeat (`passages`), with how each ended, in the words of the job's record: kept (the job holds its
change), put back (the job took its change away again because it altered the product) or unchanged (its
files are as they were found: its author changed nothing, or what it handed in was refused), and how many
groups were sent back to their author. A group can be put back without having been sent back. A group's
tokens are those counted when the layer of the groups was settled, while the units' rows are of the
delivered code. Of a group's units and files the report names the first fifty and states how many there
are.

## Commands for use without a job

    nanolize product-fingerprint FILE [--output F]
    nanolize product-compare REFERENCE CANDIDATE [--json]
    nanolize product-measure REFERENCE CANDIDATE [--json]
    nanolize product-prepare PATH --product block.json --state-root DIR --output manifest.json --allow-execution

`product-fingerprint` writes a media file's fingerprint; `product-compare` compares two media files or
fingerprints and ends with 0 for equal, 1 for different, 2 for an error. `product-measure` says how far the
pictures of two renders are apart, frame by frame: each side is a directory of PNG pictures (taken in the
natural order of their names) or a film, and the answer is each of the five figures of visual mode with its
fixed bound and the frames above it. It ends with 0 for within the bounds, 1 for outside them or for two
directories that do not hold the same number of pictures, 2 for an error. `product-prepare` is the trial of
stage 01 (the MCP tool `prepare_product`): it renders every declared command once on the original and the
probe a second time, where a job would render, and writes the generated manifest.
