# Contribute a regression

Use invented records only. Open an issue for a reproducible problem or a pull request with a focused test. Include the preview version, Python version, command, expected result and observed exit and verdict. For sensitive defects follow [SECURITY.md](SECURITY.md).

On Linux with Python 3.12, run from the source root. The tests use temporary files and loopback HTTP servers on ephemeral ports. They need no credentials or external services.

```sh
PYTHONPATH=src python3 -B -m unittest discover -s tests -v
```

Check that discovery ran the CLI, HTTP, multi-source and report tests and ended with `OK`. The HTTP tests run two synthetic responders and compare their requests with the plan. Tests cover denied evidence, redirects, partial losses, swapped requirements, altered reports and agreement of the two decisions. CI also checks the installed wheel and uses Ruff 0.17.8 and mypy 1.19.0 for the following checks.

```sh
ruff check src tests examples
ruff format --check src tests examples
mypy src/retrieval_replay
```

For a small reproducer, run `PYTHONPATH=src python3 -B -m retrieval_replay demo repaired --export fresh.json` in a clean directory with the source tree, then change only `after.badge.hits` to `["badge-v1","badge-v2"]`. Replay should now HOLD even though the same ID ranks first on both sides. See [the version test](tests/test_cli.py).

Keep reviews specific and respectful. Explain the decision that changes and how a maintainer can reproduce it. Contributions use the [MIT license](LICENSE).
