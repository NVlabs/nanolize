# Claude Code on macOS — experimental host contract

**Offline by default.** The normal adapter CLI refuses `"sandbox": "seatbelt"` before login or
launch. Neither the job, settings JSON, prompt, worker environment nor a previous successful
probe can authorize direct access. Bubblewrap remains the default. There is no automatic
fallback. The fixed native verifier supports a disposable, tool-free controller preflight.
General authenticated jobs remain disabled. No live invocation has been qualified.

## What an owner would authorize

The trusted host calls the selected adapter's private `_call(..., approval=...)` with a
process-local `_claude_seatbelt._Approval`. It must set **both** `outbound_tcp=True` and
`authorize_key=True`. The host names the adapter, physical workspace, trusted settings file,
resolved native executable, exact model, future monotonic deadline, positive estimated dollar
budget, dedicated owner key file, trusted verifier and any frozen workspace children. The
host must establish ownership and consent out of band. This Python object is single-use in
one process. It provides no identity verification, cross-process quota or durable consent.
Never deserialize it from a job or accept a verifier from the workspace.

* One invocation consumes the grant before admission. A failed proof, failed start, timeout
  or cancellation requires fresh approval. Use one author attempt. Controller retries are
  disabled. Unsupported path overrides, virtual environment setup, mapped dependencies and
  prompt prefixes are refused. No device, Python environment or package-tree grant is added.
  Ordinary author token counting and general project test execution remain unqualified.
* Only `_ControllerProbe` may receive approval for a non-fixture handoff. The host pins
  SHA-256 digests for the verifier and resolved Claude binary from a trusted installation.
  The verifier checks the expected profile bytes and every parameter. It checks the real
  launcher using the already permitted system shell. A separate native process applies the
  same bytes and parameters to itself through the private Darwin
  `sandbox_init_with_parameters` interface before exercising the shared native checks.
  This adds no executable grant. Requalify both mechanisms on each OS build. The helper
  starts as trusted host code, so a digest supplied by a job would defeat this design.
* The host checks a fresh reply and two loopback connections on each address family.
  Fresh admission, marker and executable identity checks precede delivery. No Claude output
  is involved in the proof. Other verifier callbacks can deliver only synthetic markers.
* A controller can read its workspace. Authors and structured roles can write theirs except
  frozen inputs. Exposures stay read-only. Private home and temporary storage are writable.
  Only a structured role gets a separate writable answer directory. The other runtime reads
  qualified here are `hw.pagesize_compat` and the single system ICU file
  `/usr/share/icu/icudt78l.dat`. Requalify on other builds. Stable, owner-controlled storage
  and no concurrent untrusted writers are required. Scans cannot close every replacement
  race. Process supervision can miss descendants that detach and become reparented.

## Disclosure and billing

The only network addition is `(allow network-outbound (remote tcp "*:*"))`. As with the
[Linux adapter's open network](graph-rewrite.md#L4585-L4594), **any readable data can be sent
to arbitrary destinations**, including credentials. Assume access to loopback, LAN, private
and link-local services on any TCP port, including services that can act on the user's
behalf. Tested native filters could not express the desired subnet exclusions and a
same-port localhost exclusion allowed a connection. No domain, model, TLS or request
filter is enforced. The profile adds no UDP, inbound bind, Unix socket or Mach lookup grant.
Local probes cover representative operations only. DNS, trust services, external TLS,
proxies and actual headless startup remain unqualified. Do not widen IPC to resolve a failure.

Use a dedicated file in a private owner directory outside all inputs and records. Require
a physical path, mode 0700 directory, mode 0400 or 0600 file, one link and no extended ACL.
The host passes [an API key](https://code.claude.com/docs/en/authentication) only through
`ANTHROPIC_API_KEY` in the fresh child's environment. Claude and potentially its children can
read it. Bare mode, subprocess scrubbing and nonessential traffic settings are client controls.
There is no Keychain lookup, renewal bridge or account credential fallback in this adapter.
The host clears its handoff mapping on exit. It cannot erase process memory or revoke a key.

The adapter sets `CLAUDE_CODE_TMPDIR` to private scratch, drops stderr and projects bounded
JSONL into the existing event reader. Exact
key echoes, including JSON escapes, refuse publication. Commands, reference paths and answers
can still contain sensitive content or transformed secrets. A writable workspace can retain
them. Use only disposable data. Count a timed-out stream as partial. A rejected stream can
lose usage evidence. Verify charges independently.

## Credential-free hosted checks

The [existing CI workflow](../.github/workflows/ci.yml) checks Apple Silicon on
`macos-26`. A manual run adds `macos-15` and requires real Bubblewrap on Ubuntu.
Set the manual input `qualification_only=true` for the short run. It runs the same
boundary checks and targeted controller and prompt regressions, omitting the full
suite and distribution job. Leave it off for the usual full run.

The macOS jobs use the image's Homebrew Python at `/opt/homebrew/bin/python3`.
The short run also reports ownership, modes, links and ACLs along the paths to
the cached Python 3.12.10 used in the earlier run and the selected interpreter.
The cached interpreter is inspected only. A missing comparison path fails the
diagnostic. The selected interpreter must pass normal executable admission.
The ACL listing is diagnostic only. The executable mode check does not evaluate ACLs.

The macOS jobs run the native controller verifier against a compiled CLI double,
synthetic files and loopback services. They also check admission, credential handling
and backend selection. No Claude installation or account is required.
The [CI driver](../scripts/ci_claude.py) rejects skips and compares successful test
IDs with reviewed SHA-256 digests. For an intentional suite change, review every
changed ID before updating the count and digest. Hash sorted, fully qualified IDs
with one LF after each name.

The [hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
have network access and passwordless sudo. Keep secrets out of these jobs and their logs.
Passing checks cover the recorded runner build and fixtures. Host integration, external
network isolation, DNS, TLS and the installed Claude binary still need separate qualification.

## Prepare the isolated guest without credentials

Use a fresh macOS VM, initially without a network adapter. Disable host shares, clipboard,
device forwarding, host service access and account sync. Import only the reviewed source
subset, an approved native CLI, a trusted Python 3.12 installation and Apple build tools
through read-only media. Remove the media before testing. Do not copy an account home,
Git metadata, private projects or credentials. Abort if isolation cannot be verified.
For later external checks the guest network must independently exclude the host, LAN and
metadata services. Plain NAT alone provides no evidence of that restriction.

Build the verifier from reviewed sources in a private directory outside the smoke tree.
Use absolute physical paths. Record both digests and verify them independently before the
future grant. Never let an agent or workspace select the build or supply a digest.

```sh
umask 077
bin=$(mktemp -d /private/tmp/claude-verifier.XXXXXXXX)
/usr/bin/cc -std=c11 -D_DARWIN_C_SOURCE -Wall -Werror scripts/claude_seatbelt_probe.c -o "$bin/verify"
/usr/bin/shasum -a 256 "$bin/verify" /opt/homebrew/bin/claude
```

Create a fresh owner-only root under `/private/tmp`. Use the same 32 ASCII characters
from `secrets.token_hex(16)` for each independent file below. This public fixture marker
is separate from the verifier's one-time challenge.

* Create `work/visible`, `work/frozen/data`, `dep/data`, `records/log`, `peer/secret` and
  `private/{source,tests,credential,state}`. The credential marker contains no key.
  Create `work/frozen-link` targeting `frozen/data` and `work/dependency-link` targeting
  the absolute path of `dep/data`. Listen on the disposable Unix socket `private/broker`.
* Use separate empty `account`, `scratch` and `owner` directories. Start a trusted
  safe-path Python process with a clean environment, a trusted absolute PATH, HOME at
  `account` and TMPDIR at `scratch`. Keep the process outside the workspace until imports
  are complete. Use the absolute `settings.json` path beside `work`. Replace ROOT with
  the physical root below. The model is a proposal awaiting explicit approval.

```json
{
  "sandbox": "seatbelt",
  "model": "claude-sonnet-5",
  "effort": null,
  "controller": {"tools": "", "timeout": 30},
  "hide": ["ROOT/private", "ROOT/peer"],
  "expose": ["ROOT/dep"],
  "record_dir": "ROOT/records"
}
```

## Separate live smoke procedure — blocked pending approval

1. First qualify a production verifier, DNS, TLS and the exact CLI build in isolation. Repeat
   the native suite with zero skips. Confirm the private profile, CLI options and the owner's
   account policies are compatible. Stop on an unknown result or a need to relax confinement.
2. Obtain separate written owner approval for a single read-only controller invocation in an
   isolated macOS VM with no sensitive local services, a disposable project and
   no other logins. Record the exact resolved model ID, CLI build, approved key source,
   outbound disclosure risk, deadline and hard limits. Use a dedicated revocable API key.
3. Require independently enforced limits, for example one billable request and USD 0.10
   total, with no fallback account. Verify those controls before connecting. If unavailable,
   stop and request explicit acceptance of the uncapped risk before reconsidering the trial.
   The [CLI budget](https://code.claude.com/docs/en/cli-reference) is an estimate and
   can overshoot. One turn does not bound [client retries](https://code.claude.com/docs/en/network-config).
4. After approval only, provision the dedicated key as `owner/key` in the guest without
   typing it into shell history, settings or a prompt. Require private storage with no
   backups or snapshots. Write the schema
   `{"type":"object","required":["answer"],"properties":{"answer":{"const":"ok"}},"additionalProperties":false}`
   at `records/schema.json`. Use one synthetic prompt, `Return exactly {"answer":"ok"}.`
5. In the trusted host construct `_ControllerProbe(binary=..., sha256=..., cli_sha256=..., marker=...)`
   with the two approved hashes and marker bytes. Use it as `verify` in a fresh `_Approval`
   for `adapter="controller"`, `workspace=work`, `frozen=(work / "frozen",)`, the approved
   physical settings, executable and key paths, and the exact approved model. Set both
   authorizations, `max_budget_usd=0.05` and `deadline=time.monotonic()+30`. From `work`
   invoke `claude_controller._call(settings, result_path, schema_path, approval=grant)`
   once with the loaded controller settings and `records/answer.json` as the result.
   Do not call the transport directly. Require a fresh successful proof, exit zero, empty
   tools, no tool evidence, matching model, one turn, exact answer, usage and cost.
   The CLI flags `--tools "" --bare --max-turns 1 --max-budget-usd 0.05` are application
   controls. Reject any anomaly. Never retry automatically.
6. On every outcome revoke the key, reconcile provider billing and request count, check
   remaining processes and records, and destroy the disposable environment. Retain only
   sanitized outcomes. A successful trial would cover this one configuration alone.
