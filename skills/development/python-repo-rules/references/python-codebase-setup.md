---
name: python-codebase-setup
description: >-
  Python code style rules, configuration, linting, formatting, type checking, CI automation, and documentation standards. Use when setting up a new project or establishing standards.
metadata:
  version: "1.0"
---

# Python Code Style, Configuration, Tools & Documentation

This reference covers how to configure modern Python tooling, naming conventions, and documentation standards.

**Use when**: Setting up any new Python project or configuring an existing one.

## Core Concepts

Use `pyproject.toml` as the central configuration and generate an `AGENTS.md` that contains the following rules along with project-specific rules.

### 1. Code Quality

- **Modern idioms & performance**:
  - Follow PEP 8 conventions (4-space indentation, clear naming).
  - Ensure `async def` functions contain genuine awaitable operations.
  - Avoid catastrophic regex backtracking (ReDoS) from nested quantifiers; test regexes against malformed inputs.
  - In ingestion loops, prefer $O(1)$ in-memory set lookups over repetitive per-item database queries.
- **Side effects & resource management**:
  - Never validate credentials (e.g., `os.environ[...]`) or execute network calls at module top level; defer to function bodies or CLI entrypoints.
  - Always close database cursors and connections using context managers or `finally` blocks.
- **Domain-specific rules (when applicable)**:
  - **Stateful external APIs** (e.g., voice/session continuity): handle HTTP 429 rate limits with exponential backoff on the *same* credential rather than eager key rotation.
  - **SQLite with WAL mode**: checkpoint WAL files (e.g., `PRAGMA wal_checkpoint` or `close_db()`) before copying or uploading database files.

### 2. Documentation as Code

Maintain docstrings alongside the code they describe. Use **Google-style docstrings** for all public modules, classes, and functions, and keep README/docs updated in the same PR as behavior changes.

### 3. Type Annotations

Always add type hints to function signatures and public APIs. Enforce presence with Ruff (`ANN` rules) and verify types with `uv run ty check`.

### 4. Automated Formatting and Linting

Use `ruff` as an all-in-one linter and formatter (replacing `flake8`, `isort`, and `black`). Run linting fixes **before** formatting so auto-fixes are formatted cleanly:

- Lint and fix: `uv run ruff check --fix`
- Format: `uv run ruff format`

### 5. Testing & Verification

Use `pytest` and maintain coverage above 80%.

- **Hermetic test isolation**:
  - Tests must never depend on or leak the host environment or local `.env` files.
  - Mock third-party APIs and explicitly clear or override sensitive environment variables (`monkeypatch.delenv(...)`).
  - Reset module-level singletons, caches, and global DB connection state in `autouse=True` fixtures to prevent cross-test contamination.
- **Feature parity**:
  - When introducing a new template, provider, or integration, include build/launch automation, task runner or Makefile aliases, documentation, and corresponding unit tests.

### 6. Working with Git & CI

- **Conventional Commits**: Follow Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `test:`).
- **Branching & hygiene**:
  - Create feature branches for non-trivial changes.
  - Never push directly or force-push to `main`.
  - Never commit credentials, `.env` files, or generated binary assets.
- **Automation**: Configure `pre-commit` in `.pre-commit-config.yaml` and GitHub Actions in `.github/workflows/ci.yml`.

### 7. Changelog Maintenance

Keep `CHANGELOG.md` updated for notable features, fixes, or breaking changes:

- **Placement**: Prepend new entries in reverse-chronological order directly below the top preamble.
- **Lifecycle & clean headers**:
  - In-flight development: `## [Unreleased] - {YYYY-MM-DD}`
  - Upon PR creation: `## [PR-{N}]({REPO_URL}/pull/{N}) - {YYYY-MM-DD}` (derive `{REPO_URL}` from `git remote get-url origin`)
  - Upon release: `## [{VERSION}] - {YYYY-MM-DD}`
  - Never commit placeholder headers like `[HASH]`, `[PR-XXX]`, or `[PR-000]`.
- **Content & scoping**:
  - Provide a 1–2 sentence `### Summary`.
  - Group bullet points under standard categories (`### Added`, `### Fixed`, `### Changed`, `### Removed`).
  - Cite specific file paths, targets, and env vars in backticks.
  - **Do NOT log internal git mechanics**: Never log merge conflict resolutions, branch rebases, or CI-trigger chores.
  - **Do NOT dump chat output**: Never paste raw assistant output, user instructions, or internal walkthrough templates into `CHANGELOG.md`.

### 8. Documentation & Research (`ctx7`)

When working with or researching external libraries, frameworks, SDKs, or tools, use `npx ctx7` (when available):

```bash
npx ctx7 library <library-name> [topic]
npx ctx7 docs <library-id> "<query>"
```

## Quick Start

Initialize a `src/`-layout package and install dev tooling (`uv add` syncs automatically):

```bash
# Install uv if not already installed
curl -LsSf [https://astral.sh/uv/install.sh](https://astral.sh/uv/install.sh) | sh

# Create a src/-layout project and add dev dependencies
uv init --package
uv add --dev ruff ty pytest pytest-cov pre-commit
```

### `pyproject.toml`

```toml
# --- Generated by `uv init --package` ---
# [project]
# [dependency-groups]

# --- Ruff Configuration (Linter & Formatter) ---
[tool.ruff]
line-length = 120
target-version = "py314"  # Adjust preferring the latest supported version

[tool.ruff.lint]
# Add "FAST" for FastAPI projects; add "FBT" or "TD" if stricter boolean/TODO rules are desired
select = [
    "D", "E", "W", "F", "G", "I", "B", "Q", "N", "C4", "UP",
    "SIM", "A", "EXE", "ISC", "RET", "ARG", "PTH", "C90", "PERF", "RUF", "ANN", "TID252"
]
ignore = ["ISC001"]  # Avoids conflict with ruff-format

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.ruff.lint.per-file-ignores]
"__init__.py" = ["E402", "D104"]
"**/tests/*" = ["D", "ANN", "ARG", "E402"]
"**/{docs,tools}/*" = ["D", "E402"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
docstring-code-format = true

# --- ty Configuration (Static Type Checker) ---
# Note: `ty check` exits 1 on warnings unless `--exit-zero-on-warning` is passed.
[tool.ty.src]
include = ["src", "tests"]

[tool.ty.rules]
unused-ignore-comment = "warn"

[tool.ty.analysis]
return-type-inference = "always"
strict-generic-narrowing = true
# Suppress for untyped third-party modules if needed
allowed-unresolved-imports = []

[[tool.ty.overrides]]
include = ["tests/**"]

[tool.ty.overrides.rules]
possibly-unresolved-reference = "warn"
invalid-assignment = "ignore"
invalid-argument-type = "warn"

# --- pytest & Coverage Configuration ---
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--strict-markers --strict-config"

[tool.coverage.run]
branch = true
source = ["src"]

[tool.coverage.report]
show_missing = true
fail_under = 80
```

### Pre-commit Automation (`.pre-commit-config.yaml`)

Running Ruff and `ty` as local `uv run` hooks keeps hook versions automatically synced with `uv.lock`:

```yaml
repos:
  - repo: [https://github.com/pre-commit/pre-commit-hooks](https://github.com/pre-commit/pre-commit-hooks)
    rev: v5.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-toml
      - id: check-yaml

  - repo: local
    hooks:
      - id: ruff-check
        name: ruff check
        entry: uv run ruff check --fix
        language: system
        types_or: [python, pyi]

      - id: ruff-format
        name: ruff format
        entry: uv run ruff format
        language: system
        types_or: [python, pyi]

      - id: ty
        name: ty check
        entry: uv run ty check
        language: system
        types: [python]
        pass_filenames: false
```

```bash
uv run pre-commit install
# Test without committing
uv run pre-commit run --all-files
```

### CI Automation (`.github/workflows/ci.yml`)

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:

jobs:
  quality:
    name: Lint, Format & Type Check
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Install uv and set up Python
        uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
          python-version-file: ".python-version"

      - name: Install dependencies
        run: uv sync --locked

      - name: Run Ruff linter
        run: uv run ruff check --output-format=github

      - name: Run Ruff formatter check
        run: uv run ruff format --check

      - name: Run ty type checker
        run: uv run ty check

  test:
    name: Test & Coverage
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Install uv and set up Python
        uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
          python-version-file: ".python-version"

      - name: Install dependencies
        run: uv sync --locked

      - name: Run pytest with coverage
        run: uv run pytest --cov=src --cov-report=term-missing --cov-report=xml

      - name: Upload coverage report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: coverage-report
          path: coverage.xml
```

## Best Practices Summary

1. **Use `uv`, `ruff`, `ty`** — unified package management, linting, formatting, and type checking
2. **Automate checks** — run `pre-commit` locally and enforce in GitHub Actions
3. **120-character lines, 4-space indentation** — clean, PEP 8–compliant readability
4. **Descriptive names** — clarity over brevity
5. **Absolute imports** — more maintainable than relative imports
6. **Google-style docstrings** — document every public module, class, and function
7. **Keep docs updated** — treat documentation and `CHANGELOG.md` as code
8. **Hermetic tests (>80% coverage)** — isolate env vars, mocks, and shared state
9. **Single Python version source** — pin via `.python-version` (targeting Python 3.14 or latest compatible)