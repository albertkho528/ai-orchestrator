# Installation

## Prerequisites
- **Python 3.11 or newer** (download from https://www.python.org/downloads/ if not installed).
- **Git** (download from https://git-scm.com/downloads).

## Setup (No Third-Party Packages Required)
```bash
git clone https://github.com/albertkho528/ai-orchestrator.git
cd ai-orchestrator
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Optional editable install so you can type `ai-orchestrator` directly without `PYTHONPATH=src`:
```bash
python3 -m pip install --no-build-isolation -e .
```
