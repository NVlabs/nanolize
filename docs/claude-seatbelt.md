# Claude Code on macOS — experimental host contract

**Offline by default.** The normal adapter CLI refuses `"sandbox": "seatbelt"` before login or
launch. Neither the job, settings JSON, prompt, worker environment nor a previous successful
probe can authorize direct access. Bubblewrap remains the default. There is no automatic
fallback. The fixed native verifier supports a disposable, tool-free controller preflight.
General authenticated jobs remain disabled. No live invocation has been qualified.

**Native subscription use is blocked.** The installed CLI failed to save a login in
its isolated configuration directory. Keep the current permissions and stop sign-in
trials pending a supported storage path. This branch is ready for review of the
confinement design only. See the [authentication decision](#authentication-decision).

## What an owner would authorize

The trusted host calls the selected adapter's private `_call(..., approval=...)` with a
process-local `_claude_seatbelt._Approval`. The host names the adapter, physical workspace, trusted settings file,
resolved native executable, exact model, future monotonic deadline, positive estimated dollar
budget, trusted verifier and any frozen workspace children. The
host must establish ownership and consent out of band. This Python object is single-use in
one process. It provides no identity verification, cross-process quota or durable consent.
Never deserialize it from a job or accept a verifier from the workspace.

| Mode | Required authority | Scope |
| --- | --- | --- |
| CLI-managed authentication | `native_auth=True`, `key_file=None`, `authorize_key=False`, `outbound_tcp=False` | Offline qualification of a tool-free controller with the pinned verifier |
| API key | `native_auth=False`, dedicated owner key file, `authorize_key=True`, `outbound_tcp=True` | Separate grant for arbitrary outbound TCP and the mDNSResponder socket, never a fallback |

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
* The host checks a fresh reply. In TCP mode it requires two loopback connections on
  each address family. Offline it requires denial of TCP and UDP in parent and child
  and no observed traffic at the local listeners.
  Fresh admission, marker and executable identity checks precede delivery. No Claude output
  is involved in the proof. Other verifier callbacks can deliver only synthetic markers.
* A controller can read its workspace. Authors and structured roles can write theirs except
  frozen inputs. Exposures stay read-only. Private home and temporary storage are writable.
  Only a structured role gets a separate writable answer directory. The other runtime reads
  qualified here are `hw.pagesize_compat` and the single system ICU file
  `/usr/share/icu/icudt78l.dat`. Requalify on other builds. Stable, owner-controlled storage
  and no concurrent untrusted writers are required. Scans cannot close every replacement
  race. Process supervision can miss descendants that detach and become reparented.

## Offline native authentication qualification

Use the disposable controller layout below. The pinned CLI gets a clean environment,
private writable `HOME`, `CLAUDE_CONFIG_DIR=$HOME/.claude` and private temporary storage.
The adapter never consults the account directory, passes an OAuth token, reads a Keychain
item or invokes the Linux login keeper. The proof requires empty scratch directories.
An ordinary new session therefore has **no owner login**. No new filesystem, Mach,
executable or network permission is granted.

The installed Claude Code 2.1.345 help says `--bare` skips OAuth and Keychain access.
The native mode instead uses `CLAUDE_CODE_SAFE_MODE=1`, `--restricted`, empty tools
and settings sources, strict MCP configuration, disabled slash commands and no session
persistence. Managed policy can still apply. These flags supplement the OS boundary.

After the offline proof the adapter runs the pinned CLI's `auth status --json` with the
same launcher, profile, environment and workspace. It sends no input and allows at most
three seconds of the remaining deadline and 16 KiB of output. Require successful exit,
a stored, logged-in `claude.ai` account, first-party provider and Pro or Max subscription.
Reject any API key source, even alongside a subscription, conflicting tiers and unknown
status fields. This catches synthetic Console and mixed logins before headless startup,
where the installed CLI previously stalled. A missing or inconclusive status ends the attempt.

After fresh admission and identity checks, the adapter sends a stream-JSON `initialize`
control request before writing user input. Require a matching success response, first-party
provider and the same plan. The only optional account fields are `email` and `organization`.
Both must be nonempty printable strings of at most 256 characters without surrounding
whitespace. Email must have one @ between nonempty parts and no whitespace. These checks
validate the response shape only. Discard identity fields immediately, retain only the
plan for the comparison and never log the status, control response or stderr. Python
cannot guarantee memory erasure. The subsequent
system initialization must report no API key source, no tools or MCP servers and the
pinned model. Without a known key to redact, the controller retains only approved
metadata, numeric accounting and the exact JSON answer `{"answer":"ok"}`. It discards
message IDs, text, diagnostics and the control reply. A missing result can lose usage
evidence. This format is specific to the smoke test.

On macOS 27.2.1 arm64, the unmodified CLI initialized offline. A separate disposable
test used an invalid synthetic access marker in the upstream `_claude_login.handed`
format, without a refresh token. Both Pro and Max fixtures were recognized. Even the
invalid marker could make `auth status --json` report a local login. This checks format
compatibility only. It establishes neither entitlement nor a billing route. The test
fixture is never installed by the adapter. Do not copy a real login into a session.

## Authentication decision

Keep subscription credentials entirely under the control of the owner and the
unmodified CLI. [Anthropic's credential rules](https://code.claude.com/docs/en/legal-and-compliance)
distinguish direct user sign-in from a developer collecting or forwarding credentials
or routing usage for users. Confirm the applicable terms for a distributed adapter
before enabling it. Do not add an OAuth input to Nanolize.

* **Private CLI login remains unresolved.** [Claude Code](https://code.claude.com/docs/en/authentication)
  documents a mode 0600 file under `CLAUDE_CONFIG_DIR` after a rejected Keychain
  write. On the tested build the CLI selected the right directory, but no credential
  file remained after sign-in failed. A synthetic writer could create a private file,
  update locks and replace the file atomically. Separate `chmod` and `fchmod` calls on
  the credential file were denied. The sign-in observations do not establish that
  Claude attempted either call or even entered the fallback. A denied service lookup
  may differ from a rejected write. No further permission grant follows from this test.
* **Owner-run automation is separate.** [`claude setup-token`](https://code.claude.com/docs/en/authentication)
  issues a one-year token for an owner to supply through
  [`CLAUDE_CODE_OAUTH_TOKEN`](https://code.claude.com/docs/en/env-vars) to a non-bare
  CLI process. Exporting it to Nanolize exposes it to the parent. Forwarding it would
  put the adapter in the credential path. The worker filters it, the native launcher
  builds a fresh environment and the preflight rejects OAuth variables. There is no
  supported child-only input here. Do not put tokens in settings, files or arguments.
* **Local status is insufficient.** Under the offline controller policy, Claude Code
  2.1.345 returned exit 1 and `authMethod=none` with empty storage. With only a fixed
  invalid environment marker, a separate status-only probe returned exit 0,
  `loggedIn=true` and `authMethod=oauth_token`, with no stored login or subscription
  tier. Both responses failed the adapter's plan check. Never accept this signal as
  proof of entitlement, billing or credential validity.
* **Linux keeps its existing behavior.** The Bubblewrap
  [login keeper](../src/nanolize/runners/_claude_login.py) reads the file-based
  account login, excludes refresh material from the session copy and can invoke
  the host CLI to renew the account. Reusing it would give Nanolize custody of
  subscription credentials. Seatbelt does not use this bridge.

## Owner-operated login experiment — suspended

### Conditions for reconsideration

Require a documented CLI-managed storage path compatible with the current denials
and a credential-free reproduction of the relevant save operation. The checks below
are future review criteria. No further login or live test is authorized by this guide.

1. Keep the native adapter offline. For a future login-only experiment obtain owner
   approval for the exact CLI, sandbox, network exposure and sign-in destinations.
   Use the isolated fixture below. Verify empty private storage and the network policy
   before login. Give only the owner an interactive terminal directly attached to the
   pinned, confined CLI with the same fresh `HOME`, absolute `CLAUDE_CONFIG_DIR` and
   private temporary storage. The installed CLI advertises `claude auth login --claudeai`
   for subscription login. Never select Console. Only the owner may complete the
   [official flow](https://code.claude.com/docs/en/legal-and-compliance). No login URL,
   code, token, transcript or callback should pass through Nanolize.
2. [Claude Code storage](https://code.claude.com/docs/en/authentication) scopes the macOS
   Keychain entry to the config directory and documents a private `.credentials.json`
   fallback when the Keychain rejects a write. A new directory cannot be assumed to
   reuse an existing login. Leave Keychain access denied. Only the CLI may create or
   renew its login. Do not seed files, copy state or expose the host home. Stop if the
   CLI needs a browser launch, listener, Keychain access or extra permissions that the
   profile denies. Verify the CLI's own DNS, TLS, storage, renewal and logout behavior
   separately. The private file can be read by processes with the same home grant.
   Use no tools or untrusted code. Verify cleanup and revoke the trial login on exit.
   No live path currently preserves a login across proof and launch. Any future change
   must preserve the initial empty-directory proof, rescan after sign-in and recheck
   the exact policy and protected identities before allowing a prompt.
3. Before enabling a live trial, review that change separately and obtain explicit owner
   approval for the exact build, model, account, network exposure and limits. Confirm
   subscription eligibility and extra-usage settings independently. If a hard request
   or spending cap is unavailable, require explicit acceptance of that risk. One CLI
   turn and an estimated client budget cannot bound provider requests or charges.
4. Use one fresh read-only controller fixture, no tools, no adapter retries, a 30-second
   deadline, one turn, a USD 0.05 estimated CLI budget and the fixed schema and prompt
   below. Repeat proof and admission. No native online grant exists today. Refuse an
   unexpected account, route, tool event, model, answer or missing usage. Verify cleanup
   and reconcile provider activity on every outcome. Never switch to API-key billing.

## Disclosure and billing

The offline profile grants no network access. Explicit `outbound_tcp=True` adds exactly
these two rules, with no additional filesystem grants.

```scheme
(allow network-outbound (remote tcp "*:*"))
(allow network-outbound (literal "/private/var/run/mDNSResponder"))
```

The socket permits access to a local service, including potential DNS-SD operations
and disclosure through DNS queries. It does not restrict hostnames. As with the
[Linux adapter's open network](graph-rewrite.md#L4585-L4594), **any readable data can be sent
to arbitrary destinations**, including credentials. Assume access to loopback, LAN, private
and link-local services on any TCP port, including services that can act on the user's
behalf. Tested native filters could not express the desired subnet exclusions and a
same-port localhost exclusion allowed a connection. No domain, model, TLS or request
filter is enforced. There is no UDP, inbound bind, other Unix socket or Mach lookup grant.
The verifier tests a disposable unrelated Unix socket and checks Mach lookup denials for
preferences, DNS-SD, directory, security and trust services without contacting them.

On macOS 27.2.1 arm64 a credential-free helper under the generated controller policy
resolved `api.anthropic.com` only with networking enabled. It completed one IPv4 TLS 1.3
handshake on port 443 with SNI, SAN and chain verification and sent no HTTP request.
The helper loaded public roots before confinement. The CA file remained inaccessible
inside Seatbelt. This does not qualify the CLI's own resolver or trust store, IPv6 TLS,
proxies, authentication or inference. Repeat qualification on other builds. Keep external
checks out of the synthetic suite and never disable certificate validation.

For API-key mode use a dedicated file in a private owner directory outside all inputs and records. Require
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

## Separate API-key smoke procedure — blocked pending approval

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
