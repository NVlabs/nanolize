# Claude Code on macOS — experimental host contract

**Offline by default.** The normal adapter CLI refuses `"sandbox": "seatbelt"` before login or
launch. Neither the job, settings JSON, prompt, worker environment nor a previous successful
probe can authorize direct access. Bubblewrap remains the default. There is no automatic
fallback. Only the disposable native test host currently supplies the verifier for direct
calls. There is no supported live invocation yet.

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
* The trusted verifier receives the admitted paths, private layout, launcher prefix, identity
  snapshot, deadline, fresh challenge and two loopback ports. It runs credential-free checks
  under the exact profile. The host requires the full response and observes both connections
  on each address family. A second scan and identity checks precede key delivery. The test
  verifier requires a byte-for-byte match with the locally compiled fixture. A real verifier
  must be independently trusted and must never ask Claude to attest to its own restrictions.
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

The adapter drops stderr and projects bounded JSONL into the existing event reader. Exact
key echoes, including JSON escapes, refuse publication. Commands, reference paths and answers
can still contain sensitive content or transformed secrets. A writable workspace can retain
them. Use only disposable data. Count a timed-out stream as partial. A rejected stream can
lose usage evidence. Verify charges independently.

## Separate live smoke procedure — blocked pending approval

1. First qualify a production verifier, DNS, TLS and the exact CLI build in isolation. Repeat
   the native suite with zero skips. Confirm the private profile, CLI options and the owner's
   account policies are compatible. Stop on an unknown result or a need to relax confinement.
2. Obtain separate written owner approval for a single read-only controller invocation in an
   isolated macOS account or VM with no sensitive local services, a disposable project and
   no other logins. Record the exact resolved model ID, CLI build, approved key source,
   outbound disclosure risk, deadline and hard limits. Use a dedicated revocable API key.
3. Require independently enforced limits, for example one billable request and USD 0.10
   total, with no fallback account. Verify those controls before connecting. If unavailable,
   stop. The [CLI budget](https://code.claude.com/docs/en/cli-reference) is an estimate and
   can overshoot. One turn does not bound [client retries](https://code.claude.com/docs/en/network-config).
4. Proposed model `claude-sonnet-5` requires owner approval and an availability check.
   Pin that exact ID in both settings and grant. Stop if unavailable. Use only the
   Read tool, a 30-second absolute deadline, one turn and a USD 0.05
   CLI budget. Ask for one JSON object with a fixed synthetic answer and no tool use.
   Require the fresh preflight, successful exit, expected model, schema, usage and cost.
   Stop on the first anomaly. Never retry automatically.
5. On every outcome revoke the key, reconcile provider billing and request count, check
   remaining processes and records, and destroy the disposable environment. Retain only
   sanitized outcomes. A successful trial would cover this one configuration alone.
