# TODO

- TODO#4 Replace mypy with ty once ty 1.1.0 or later is installable under the `exclude-newer` cutoff in `[tool.uv]`: in `pyproject.toml`, swap `mypy` for `ty` in the `dev` extra, delete `[tool.mypy]`, and run `make update_uv_lock`; replace the `mypy` Make target with a `ty` target checking `src/calc` and `tests` in alphabetical position (drop the `.mypy_cache` mkdir, since ty keeps no cache in the project) and update `all` and its help text; remove the `.mypy_cache` mount from `calc_dev`; rename the `mypy` job, its step, and its `needs` entry in `.github/workflows/ci.yml`; remove `.mypy_cache` from `.gitignore` and `.dockerignore`; update the mypy mentions in AGENTS.md, including the "mypy strict mode" note under Code Style. Verify with `make all` and by confirming `make ty` fails on a deliberately mistyped file in a scratch copy

Next ID: TODO#5
