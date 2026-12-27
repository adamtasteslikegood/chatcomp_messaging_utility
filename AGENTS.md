# Working on chatcomp

Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup and the checks used in CI. Match changes to [TODO.md](TODO.md), [ROADMAP.md](ROADMAP.md) and the relevant [SPEC-02 acceptance criteria](docs/specs/02-chatcomp-utility-professionalization.md).

- Edit the package in `src/chatcomp/`. Keep imports free of filesystem, environment loading, logging and provider side effects. The legacy launcher delegates to the package.
- Preserve string and structured message content, tool call IDs and transcript round trips. Keep answer data on stdout and diagnostics on stderr.
- Use temporary directories, fake credentials and loopback fixtures in `tests/`. Keep both MCP transports covered. Do not read or publish local secrets or conversations to reproduce a bug.
- Run Ruff lint and format checks, pytest under coverage and the coverage report. For packaging changes also run the core wheel check from [CI](.github/workflows/ci.yml).
- Review the diff and open PR comments. Explain tested behavior and any checks you could not run.
