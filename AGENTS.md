# AGENTS.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Key Features

- Comment support (`#`)
- Operator aliases (`＋`, `－`, `×`, `x`, `X`, `÷`, `^`)
- Time calculations with English/Japanese natural language support
- Time output formats (`as <format>` directive, `format` session command)
- Interactive shell with history (`?` for previous result)
- Number formatting with thousands separators
- Unit handling (non-time units like `個`, `円`, `kg` are ignored)
- Help command (`help`)

## Architecture

Python-based command-line calculator with secure expression evaluation using AST (Abstract Syntax Tree) parsing.

**Processing Pipeline**:

1. `src/calc/__main__.py`: Parse comments, extract the trailing `as <format>` directive,
   handle `?` substitution, convert time formats
2. `src/calc/evaluator.py`: Parse to AST and evaluate with security restrictions
3. `src/calc/__main__.py`: Format output (thousands separators, time formatting per the
   `as` directive or the session default set by the `format` command)

**Security Model**: The evaluator uses a whitelist approach:

- `_ALLOWED_BINARY_OPERATORS`: Only basic math operators (+, -, *, /, %, **);
  unary +/- are handled separately in `_eval_node`
- `_ALLOWED_FUNCTIONS`: Math, rounding, and aggregate functions, timedelta
- `_ALLOWED_CONSTANTS`: Just pi and e

Never add functions that could execute arbitrary code or access the filesystem.

**Round-trip Invariant**: History reuse (`?`) substitutes the formatted output string
into the next expression, so every time output format must re-parse as valid input.
When adding or changing output formats, emit only text the input grammar in
`time_utils.py` accepts (e.g. unit formats keep the unit word: `90 min`, never a bare
`90`), and extend the input patterns if a new output shape needs them.

## Code Style

- **Python**: 3.11+ with type hints required (annotations enforced by Ruff, types checked with ty)
- **Line Length**: 100 characters
- **Linting (ruff)**: A, ANN, B, C4, E, W, ERA, F, I, N, PT, Q, S, SIM, UP

## Common Development Commands

```bash
make all         # Run all checks (see `make help` for what it includes)
make test        # Run tests
make format      # Run all formatting
make lint        # Run all linting
make ty          # Type check
make help        # Show all available targets
./calc           # Run calculator (interactive)
./calc_dev <cmd> # Run a command (e.g. pytest, ty) in the dev image against the working tree
```

When `make trivy` reports vulnerabilities whose fixed versions the distribution already ships, run `NO_CACHE=1 make trivy` to rebuild the cached layers that still hold the old packages.

## Documentation Maintenance

The project maintains feature documentation in multiple places with specific roles:

- **Help command** (`src/calc/help_text.py`): Quick reference for users during calculator use - minimal content only
- **README.md**: Detailed user documentation with examples for all features
- **AGENTS.md**: Architecture, development commands, and implementation details for AI/developers

## Decisions

- **Dependencies pinned in `uv.lock`**: Both the container images and local installs without containers (see README) install from `uv.lock`, so every environment runs the tested versions. Runtime and development dependencies are resolved together, so a development tool may constrain a runtime version; this is accepted as keeping the tested and shipped versions identical
- **Development dependencies as an extra**: `dev` stays in `[project.optional-dependencies]` rather than `[dependency-groups]`, because `uv sync` installs the `dev` group by default but not extras, so a plain `uv sync` installs only what the application needs
- **No platform restriction in `uv.lock`**: `[tool.uv] environments` is left unset because narrowing it drops only wheels, not packages, while making installs fail on unlisted platforms; revisit if the daily update check keeps reporting lock changes caused only by platforms nobody uses
- **Permanent package upgrade in the image**: The Dockerfile always runs `apt-get upgrade` instead of upgrading only the packages a CVE names, so Debian security fixes reach the image without a commit: when the published image has a CVE with a fixed version, run the CI workflow manually from GitHub to rebuild it, and tell rebuilds of the same commit apart by the `org.opencontainers.image.created` label; the cost is a slightly larger image and builds that depend on the Debian mirrors
- **System Python in images**: The Dockerfiles run `uv sync` with `UV_PROJECT_ENVIRONMENT=/usr/local` instead of creating a venv, so the installed commands stay on the default `PATH`
