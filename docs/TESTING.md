# Testing Guide

Run the full test suite (unit, security, example math verifier, and end-to-end CLI workflow):

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Syntax check all source, test, and example files:
```bash
python3 -m compileall -q src tests examples
```
