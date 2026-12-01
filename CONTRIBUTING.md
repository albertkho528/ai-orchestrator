# Contributing to ai-orchestrator

## Branching & Pull Requests
- `main` is the canonical stable branch. Do not push untested changes directly to `main`.
- Create a short-lived feature branch (`feat/<topic>`, `fix/<topic>`, `docs/<topic>`) and open a Pull Request against `main`.
- Avoid permanent staging or develop branches.

## Commit & Release Conventions
- Follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
- Follow [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`).

## Local Verification Before Opening a PR
```bash
python3 -m compileall -q src tests examples
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
