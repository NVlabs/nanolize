# Contributing to nanolize

Pull requests are welcome. These are the suites CI runs, and the commands that run them locally, from the repository root:

```bash
python -m unittest discover -s tests -v        # core and agent boundary tests
node --test tests/*.test.cjs tests/*.test.mjs  # the JavaScript tests
python examples/run_demo.py
python examples/run_capability_demo.py
python scripts/sync_workflow_docs.py --check
python scripts/sync_prompt_docs.py --check
python -m compileall -q src tests examples
```

Two checks are easy to miss:

- `sync_prompt_docs.py --check` fails until `docs/prompts.md` is regenerated after a prompt or tool description change. Run `python scripts/sync_prompt_docs.py` and review the diff.
- Some verifier tests run the real pytest and skip silently without it. Install it first: `python -m pip install pytest pytest-xdist`.

`python scripts/run_tests.py` runs the unit tests in parallel, about 1.5 minutes against about 25 for the serial suite.
