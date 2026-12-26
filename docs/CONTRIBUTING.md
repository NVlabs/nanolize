# Contributing to nanolize

Pull requests are welcome. Install the checkout in editable mode first, then run the checks CI executes from the repository root:

```bash
python -m pip install -e .
python -m unittest discover -s tests -v              # core and agent boundary tests
node --test tests/*.test.cjs tests/*.test.mjs        # JavaScript tests
python docs/examples/run_demo.py
python docs/examples/run_capability_demo.py
python scripts/sync_workflow_docs.py --check
python scripts/sync_prompt_docs.py --check
python -m compileall -q nanolize tests docs/examples
python scripts/build_distribution.py --output-dir dist/release
```

Three details are easy to miss:

- `sync_prompt_docs.py --check` fails until `docs/prompts.md` and `tests/prompt_*.json` are regenerated after a prompt, self-check script, or tool description change. Run `python scripts/sync_prompt_docs.py` and review the diff.
- Verifier tests invoke the real `pytest`, and product-mode tests render the sample film with `ffmpeg` and trace renders with `strace`; without them those tests skip silently. Install `python -m pip install pytest pytest-xdist` and ensure `ffmpeg` and `strace` are on `PATH`.
- Pushes to `main` and pull requests execute the unit suite across six shards (`python scripts/ci_tests.py --shard K/6 --jobs auto`), while manual `workflow_dispatch` runs the whole suite in one process; locally, `python scripts/run_tests.py` runs the test classes in parallel across worker processes.
