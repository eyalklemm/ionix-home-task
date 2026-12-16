# ionix-home-task

## Setup
Requires Python 3.14+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Run tests
```bash
uv run pytest
```

## Run the code
```bash
uv run python <path/to/script.py>
```

Requirements files for tools that need them: `./setup/export_requirements.sh`.

Add runtime dependencies with `uv add <package>` and test-only ones with `uv add --dev <package>`.
Coding conventions are in `AGENTS.md`.
