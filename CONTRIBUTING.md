# Contributing

Read [the specification](docs/SPEC.md) and [architecture](docs/ARCHITECTURE.md). Start from an up-to-date main checkout and work on a focused branch. Use synthetic documents and a temporary data directory. Never commit a personal course, account token, database or generated installation.

On Windows, with Python 3.13 and uv installed, run the following in PowerShell.

```powershell
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pyright
$env:QT_QPA_PLATFORM = 'offscreen'
uv run pytest -q
```

Run screenshots separately after tests have finished. Check light and dark themes at 1280×800 and 1920×1080. Add French and English strings, tests for failures and a reference result for calculations. Use simulated external providers. See [the security policy](SECURITY.md) for private reports. Submit a small pull request with reproduction steps, results and remaining limitations.
