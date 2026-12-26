# The constraints file

<!-- agent-hint
covers: what constraints.txt records and how to make it again
source: constraints.txt, pyproject.toml, tests/test_repo_hygiene.py
generated: no
verify: grep -q "def test_the_constraints_file_covers_every_declared_dependency" tests/test_repo_hygiene.py
see: index.md
-->

`constraints.txt` records one set of versions of every dependency, direct and
indirect, that meets the floors in `pyproject.toml`, prereleases included.

It is not a lockfile. The floors in `pyproject.toml` decide what may be
installed. This file records one set, so that you can reproduce a failure.

Nothing installs from it by default. To use it:

```bash
uv pip install --prerelease=allow -c constraints.txt -e ".[dev]"
```

## Make it again

Do not edit it by hand. Generate it:

```bash
uv pip compile --prerelease=allow --extra dev pyproject.toml -o constraints.txt
```

Generate it when a floor in `pyproject.toml` changes. A test fails when the file
does not pin each declared dependency.

---
[← Accessibility](accessibility.md) · [Home](index.md) · [Next →](troubleshooting.md)
