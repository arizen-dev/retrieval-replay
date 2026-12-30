# Contribute a regression

Can you reproduce the wrong verdict with invented records? Include the preview and Python versions, the command, what you expected and the actual verdict and exit code. An issue is enough to report it. A pull request should include a focused test. For sensitive defects follow [SECURITY.md](SECURITY.md).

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

## Check installed artifacts

From the checkout run `bash smoke.sh` with Python 3.12, Bash, tar, diff and uv 0.13.5 available locally. The script runs offline. It builds a source distribution and wheel, compares archived files and installs each artifact in its own temporary environment. It clears Python path overrides and moves the extracted package source out of reach. Each install must load the CLI from that environment's site-packages and reproduce the [trace](TRACE.md). The full suite runs once against the wheel, using tests from the archive.

## Refresh the diagrams

The [overview](README.md#where-the-checks-fit) shows a plan that checks both ranks and the recorded input. Confirm that the quickstart can still check ranks alone.

The [worked comparison](docs/field-guide.md#two-ways-to-lose-evidence) uses simulated ranks. After a change, check both rows against `examples/compare.py` at 112 bytes. Raise the limit to 115. The fee should return while the permit stays third. With D2 0.7.1, from the source root run

```sh
d2 validate docs/figures/overview.d2
d2 --layout=elk --scale=1 docs/figures/overview.d2 docs/figures/overview.png
d2 validate docs/figures/evidence.d2
d2 --layout=elk --elk-padding='[top=50,left=12,bottom=12,right=12]' --elk-nodeNodeBetweenLayers=30 --elk-edgeNodeBetweenLayers=12 --scale=1 docs/figures/evidence.d2 docs/figures/evidence.png
```

Include the source and PNG together. Check the figure at phone width, with images disabled and on a dark background. Keep the claim in the surrounding text.
