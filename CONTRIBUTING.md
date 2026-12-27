# Contributing to {{PROJECT_NAME}}

Thank you for considering a contribution! This project is maintained by elyess1980.

## How to contribute

1. **Fork the repository** and create your branch from `main` (or `master`).
2. **Install dependencies** with `uv`:
   ```powershell
   uv sync --extra dev
   ```
3. **Make your changes** and follow the existing code style.
4. **Run the tests**:
   ```powershell
   uv run pytest -q
   ```
5. **Run pre-commit hooks** (if installed):
   ```powershell
   uv run pre-commit run --all-files
   ```
6. **Open a pull request** describing what you changed and why.

## Code style

This project uses:
- [black](https://github.com/psf/black) for formatting
- [ruff](https://github.com/astral-sh/ruff) for linting
- [mypy](https://github.com/python/mypy) for type checking

## Reporting issues

Open an issue on GitHub with a clear title, steps to reproduce (if a bug), and your environment (Python version, OS).

## License

By contributing, you agree that your contributions will be licensed under the MIT License.