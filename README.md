# Chat Completions Messaging Utility (`chatcomp`)

Manage chat-completions `messages` history from Python and an interactive CLI.
See [ROADMAP.md](ROADMAP.md), [TODO.md](TODO.md) and [docs/specs](docs/specs).

## Install

```sh
python -m venv .venv
.venv/bin/pip install -e ".[dev]"        # add ,server for the FastAPI stubs
cp env.example .env                       # then set HETZNER_INFERENCE_TOKEN
```

## Run

```sh
chatcomp                 # or: python -m chatcomp
chatcomp --version
```

Settings come from the environment (or `.env`): `CHAT_COMPLETIONS_URL`, `MODEL`, `STREAM`,
`MAX_RESPONSE_TIME` (ms), `HETZNER_INFERENCE_TOKEN`, `LOG_LEVEL`, `LOG_FILE`.

`openai-ccc-messaging-loop.py` still works but is deprecated.

## Develop

```sh
ruff check . && ruff format --check . && pytest
```
