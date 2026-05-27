# Contributing

Contributions are welcome. Please open an issue before submitting a large change.

## Development setup

```bash
git clone https://github.com/matthewdeanmartin/blind_prompt_toolkit
cd blind_prompt_toolkit
uv sync
uv run make pre-commit-install
```

## Running checks

```bash
uv run make check      # full local quality gate
uv run make test       # tests only
uv run make typecheck  # mypy strict
```

## Conventions

- All new code must have type annotations.
- Docstrings follow **Google style**.
- Line length is 120 characters.
- Tests live in `tests/` as plain `def test_*` functions.
