# Contributing to chatcomp

Start with [the roadmap](ROADMAP.md), [open work](TODO.md) and [SPEC-02](docs/specs/02-chatcomp-utility-professionalization.md). Check for an existing issue before filing a bug or proposing a feature. Use [Discussions](https://github.com/adamtasteslikegood/chatcomp_messaging_utility/discussions) for usage questions and [SECURITY.md](SECURITY.md) for vulnerabilities.

## Get a development checkout

Fork the repository if you need your own push target. Clone your fork or the [upstream repository](README.md#install-and-check-the-cli), then start a topic branch from an up-to-date `main`. From the checkout, use Python 3.12 or newer.

```sh
git switch -c fix/short-description
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev,mcp]"
chatcomp --version
```

Use `.\.venv\Scripts\Activate.ps1` to activate on PowerShell. The editable install picks up edits under `src/chatcomp/`. Reinstall after changing dependencies or entry points in `pyproject.toml`.

## Run the checks

```sh
ruff check .
ruff format --check .
coverage run -m pytest
coverage report
```

Run `ruff format path/to/file.py` to format a changed file. For a quick feedback loop, use `python -m pytest tests/test_transport.py -q`. Tests use temporary directories, loopback HTTP and a local MCP subprocess. They require no provider key, paid requests or running server. If MCP cases skip, check that the `mcp` extra is installed in the active environment. The transcript preparation tests use Ruff from the `dev` extra.

[CI](.github/workflows/ci.yml) runs Ruff once, tests on Python 3.12–3.15 and a separate install of the core wheel outside the source tree. The combined coverage floor is 80% across `history`, `manager`, `formats`, `config` and `session`, configured in [pyproject.toml](pyproject.toml).

## Open a pull request

Keep changes focused. Include a regression test for a fix and update help, examples or the spec when behavior changes. Target `main`, explain the user-visible result and list the checks you ran. Review the diff for local files and sensitive data. Use invented messages, placeholder credentials and minimal reproductions. Read review threads and reply with the fix or the remaining question.
