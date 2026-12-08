# AI Orchestrator

AI Orchestrator is a verification-first Python CLI and localhost dashboard for coordinating model attempts. Import answers from web chats manually, or use local Ollama models and OpenAI-compatible APIs for automated runs. Keep a record of attempts, verify outputs, and track the cost of accepted work.

The current prototype is **0.4.2**. See the [changelog](CHANGELOG.md) for what changed. Model recommendations use editable starting estimates and verified local results; they are not a claim of improved cost or quality on your workload.

## Quickstart

Requires Python 3.11 or later. From a local checkout:

```sh
python -m pip install -e .
python -m ai_orchestrator dashboard
```

Open the localhost address printed in the terminal. On Windows, you can also use `launch-dashboard.bat`. Leave the dashboard bound to localhost. Treat model outputs as untrusted and review the [security model](docs/SECURITY_MODEL.md) before enabling verifiers or external model calls.

Start with the [Cobb–Douglas microeconomics example](examples/microecon_cobb_douglas/) or the [quantitative backtest example](examples/quant_backtest_validation/).

## Documentation

- [Dashboard guide](docs/DASHBOARD_GUIDE.md) · [CLI reference](docs/CLI_REFERENCE.md) · [Windows setup](docs/WINDOWS_GUIDE.md)
- [Architecture and state machine](docs/ARCHITECTURE.md) · [Roadmap](ROADMAP.md) · [Task tracker](TASKS.md)
- [Contributing](CONTRIBUTING.md) · [Release checklist](docs/RELEASING.md) · [Security policy](SECURITY.md)

Released under the [MIT License](LICENSE).
