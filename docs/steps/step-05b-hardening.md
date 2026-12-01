# Step 5b: Hardening (done)
- Type hints across app/. New app/schemas.py (Pydantic response models) used by every endpoint.
- ruff.toml (E, F, I, UP, B, SIM; line length 100); ruff format enforced.
- requirements.txt = runtime only. requirements-dev.txt = pytest, httpx, matplotlib, ruff.
- .github/workflows/ci.yml: ruff check, ruff format --check, pytest on every push.
- 45 tests passing. Behavior unchanged.
- Setup for a new machine: pip install -r requirements-dev.txt