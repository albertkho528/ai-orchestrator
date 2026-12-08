# Contributing to AI Orchestrator

Open an issue for larger changes before starting. Use a topic branch and a pull request that explains the problem, the change, and what you verified. For a bug, include the smallest reproduction you can share, expected and actual results, and your OS and Python version.

## Local checks

From the repository root:

```sh
python -m pip install -e .
python -m compileall -q src tests examples
python -m unittest discover -s tests -v
```

When changing dashboard JavaScript, install Node.js and also run `node --check src/ai_orchestrator/static/app.js`. For behavior changes, add a focused regression test; use stubs or synthetic data rather than live API calls in automated tests. Follow the existing Conventional Commit prefixes where practical.

Do not commit credentials, personal prompts, or local run data. Report security problems privately using the [security policy](SECURITY.md). See the [release checklist](docs/RELEASING.md) for maintainer steps.
