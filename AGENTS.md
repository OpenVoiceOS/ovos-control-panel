# ovos-control-panel

A web control panel for an OpenVoiceOS device. The PyPI name is
`ovos-control-panel`. The import package is `ovos_webui`.

## Map

| Path | What it holds |
| --- | --- |
| `ovos_webui/service.py` | The FastAPI app, sign in, the command line. |
| `ovos_webui/auth.py`, `sessions.py` | The token, the host check, the cross-site check, sessions. |
| `ovos_webui/pages/<name>/` | One page of the panel: `__init__.py` (`PAGE`), `api.py`, HTML or `controlpanel.json`, `i18n/`. |
| `ovos_webui/described.py`, `static/described.js` | Pages described in `controlpanel.json`. |
| `ovos_webui/bundled/<package>/` | Pages that the panel brings for a plugin. |
| `ovos_webui/static/` | The shell: `app.js`, `app.css`, `i18n/`. |
| `ovos_webui/configio.py`, `skillsio.py`, `backupio.py`, `fsutils.py` | The writes to the device. |
| `ovos_webui/installer.py`, `pypi.py`, `updates.py` | Package search, install and update. |
| `tests/` | The test suite. |
| `docs/` | The documentation. Start at `docs/index.md`. |
| `scripts/screenshots.py` | Writes the pictures in `docs/img/`. |

## Commands

Install:

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e ".[dev]"
```

Test (`.github/workflows/build-tests.yml`, `coverage.yml`):

```bash
.venv/bin/python -m pytest tests -v
```

Lint (`.github/workflows/lint.yml`, ruff):

```bash
uv run --no-project --with ruff ruff check .
```

Documentation tables against the code:

```bash
python3 docs/check_examples.py
```

## Browser tests

`tests/test_pages_run.py` runs each page in a real browser and asserts that its
script does not throw. It needs the Playwright browser:

```bash
.venv/bin/python -m playwright install chromium
```

Without the browser, these tests skip. CI installs it (`pre_test_command` in
`build-tests.yml`) and sets `OVOS_WEBUI_REQUIRE_BROWSER=1`, so a missing
browser fails the build there.

## Rules that the tests enforce

- No committed symlink, `.venv`, `__pycache__`, `.pyc` or `.egg-info`
  (`tests/test_repo_hygiene.py`).
- `constraints.txt` pins each declared dependency (same test). Make it again
  with the command in its header.
- Each language file of the panel has the same keys as `en.json`
  (`tests/test_a11y_i18n.py`).
- `docs/dashboard.md` contains the text `port 8005`
  (`tests/test_external_links.py`).
- `docs/controlpanel.schema.json` accepts each page that the checker accepts
  (`tests/test_schema.py`).

## Do not edit

`ovos_webui/version.py` and `CHANGELOG.md`. The release workflow writes them.
